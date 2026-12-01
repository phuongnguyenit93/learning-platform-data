# Thiết lập tài liệu sự cố làm nơi tập hợp thông tin thống nhất

Trong quản lý sự cố dịch vụ (incident management), thời gian khôi phục không chỉ phụ thuộc vào việc tìm được lỗi kỹ thuật. Đội ứng phó còn phải biết **điều gì đã được xác nhận, ai đang thực hiện việc gì, quyết định nào đã được đưa ra và khi nào cần cập nhật tiếp theo**. Khi thông tin nằm rải rác trong kênh chat, cuộc gọi, dashboard, ticket và ghi chú cá nhân, một người mới vào ca trực rất khó phân biệt dữ kiện mới nhất với suy đoán đã lỗi thời.

Một **tài liệu sự cố trung tâm** (canonical incident document, hay *incident record*) là nơi được mọi thành viên công nhận để nắm trạng thái xử lý hiện tại và lần theo bằng chứng, quyết định, hành động trong suốt sự cố. Đây là một năng lực nền tảng của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**: từ phát hiện và phân cấp ảnh hưởng, tổ chức Incident Command, điều tra và giảm thiểu, đến xác nhận khôi phục, truyền thông khẩn cấp và postmortem không đổ lỗi. Tài liệu trung tâm giúp các hoạt động đó dùng chung một tập thông tin có nguồn gốc, có chủ sở hữu và có mốc thời gian.

> **Nguyên tắc:** Có **một bản ghi điều phối được chỉ định là bản chuẩn** cho mỗi sự cố. Log, trace, dashboard, ticket và bản ghi triển khai vẫn là nguồn bằng chứng gốc; tài liệu sự cố dẫn tới các nguồn đó, diễn giải trạng thái đã kiểm chứng và ghi rõ phần chưa chắc chắn. Không nên sao chép toàn bộ log vào tài liệu rồi xem bản sao là dữ liệu gốc.

## 1. Mục tiêu học tập và kết quả cần đạt

Sau bài này, bạn có thể:

1. Khởi tạo một tài liệu sự cố dùng chung ngay khi cần điều phối ứng phó, chọn nơi lưu trữ vẫn truy cập được khi hệ thống gặp sự cố.
2. Thiết kế cấu trúc tài liệu để người đọc nắm được **tình trạng hiện tại trong khoảng một phút**, đồng thời truy vết được diễn biến quá khứ.
3. Tách **sự kiện đã xác nhận**, **giả thuyết**, **hành động**, **quyết định** và **bằng chứng** để tránh biến suy đoán thành kết luận.
4. Phân công trách nhiệm cập nhật, thiết lập nhịp đồng bộ với Incident Commander (IC) và nhóm truyền thông.
5. Bảo toàn dấu thời gian, quyền truy cập và đường dẫn bằng chứng phục vụ bàn giao, xác nhận khôi phục và postmortem không đổ lỗi.

## 2. Vì sao cần một nơi tập hợp thông tin thống nhất?

Giả sử cổng thanh toán đang trả nhiều lỗi HTTP 5xx. Trong kênh chat, một kỹ sư viết “có thể do deploy”; người khác nói “đã rollback”; trên dashboard, tỷ lệ lỗi vẫn cao; nhóm chăm sóc khách hàng lại nhận được tin “đã ổn”. Cả bốn thông tin có thể đúng tại **những thời điểm khác nhau**, nhưng nếu không kèm thời gian, nguồn và mức độ xác nhận, chúng tạo ra bốn cách hiểu về cùng một sự cố.

Tài liệu trung tâm giải quyết bốn câu hỏi thực dụng:

| Câu hỏi | Phần cần đọc trong tài liệu | Giá trị khi đang xử lý sự cố |
| --- | --- | --- |
| **Hiện giờ hệ thống ra sao?** | Tóm tắt hiện tại, mức ảnh hưởng, trạng thái, lần cập nhật mới nhất | Giúp IC và các bên liên quan có cùng nhận định tại một thời điểm |
| **Đội đang làm gì và ai phụ trách?** | Danh sách hành động, người chịu trách nhiệm, hạn kiểm tra lại | Hạn chế làm trùng hoặc để việc quan trọng không có người nhận |
| **Vì sao đội chọn hướng xử lý này?** | Nhật ký quyết định và bằng chứng đi kèm | Cho phép ca sau hiểu bối cảnh, rủi ro và phương án quay lui |
| **Có căn cứ nào để tuyên bố đã khôi phục?** | Tiêu chí phục hồi, số liệu kiểm chứng, người xác nhận | Tránh đóng sự cố chỉ vì lệnh rollback đã chạy xong |

### 2.1. “Một nguồn sự thật” có nghĩa gì?

Trong ngữ cảnh này, *single source of truth* là **quy ước điều phối**, không phải tuyên bố rằng một trang tài liệu có thể thay thế hệ thống quan trắc. Một tài liệu nên có:

- **Một URL chuẩn và một mã sự cố duy nhất**, được ghim ở kênh ứng phó, ticket và lời mời họp; các bản sao nếu có phải trỏ về bản chuẩn.
- **Một phần trạng thái hiện tại được duy trì chủ động**, để không buộc người đến sau đọc hàng trăm tin nhắn.
- **Nhật ký diễn biến và quyết định có dấu thời gian**, để giải thích trạng thái đã thay đổi thế nào.
- **Liên kết đến bằng chứng gốc**: dashboard với khoảng thời gian và bộ lọc xác định, truy vấn log, trace, lịch sử triển khai, thay đổi cấu hình, ticket khách hàng.
- **Phân biệt mức độ chắc chắn**: quan sát xác nhận được khác với dự đoán về nguyên nhân gốc.

Kênh chat và cuộc gọi vẫn thích hợp để phối hợp tức thời. Bản cập nhật trạng thái công khai vẫn được viết cho khách hàng. Nhưng nếu giữa các kênh có thông tin mâu thuẫn về **trạng thái ứng phó hiện tại**, IC phải xác minh và làm rõ ở bản ghi chuẩn, sau đó cho các kênh khác dẫn lại thông tin đã thống nhất.

### 2.2. Phân biệt tài liệu sự cố với các hiện vật liên quan

| Hiện vật | Vai trò chính | Cách liên kết với bản ghi sự cố |
| --- | --- | --- |
| Incident document | Điều phối sự cố đang diễn ra và lưu diễn biến | Là trang chuẩn; chứa tóm tắt, owner, timeline, decision log, action tracker |
| Kênh chat/war room | Hỏi đáp, trao đổi nhanh, gọi người hỗ trợ | Ghim link tài liệu; chuyển quyết định và mốc quan trọng sang tài liệu |
| Dashboard/alert/log/trace | Bằng chứng đo đạc, tín hiệu từ hệ thống | Đính link truy vấn, thời gian, bộ lọc và ảnh chụp cần thiết |
| Runbook | Hướng dẫn thao tác đã chuẩn hóa | Dẫn link phiên bản được sử dụng và ghi lại khác biệt thực tế |
| Status page/thông báo khách hàng | Truyền đạt ảnh hưởng và tiến độ phù hợp từng đối tượng | Dùng thông tin IC đã xác nhận; lưu thời điểm và link thông báo |
| Postmortem | Phân tích sau sự cố và lập hành động phòng ngừa | Kế thừa timeline/bằng chứng từ tài liệu; kiểm chứng lại kết luận |

## 3. Chuẩn bị trước khi sự cố xảy ra

Khó có thể thiết kế quy trình tài liệu trong lúc mọi người đang cố khôi phục hệ thống. Đội vận hành nên thống nhất trước các thành phần sau:

1. **Vị trí chuẩn và quyền truy cập:** một kho tài liệu hoặc công cụ quản lý sự cố mà IC, người ghi chép, kỹ sư trực và người truyền thông có thể truy cập. Cấp quyền xem/sửa theo vai trò; kiểm tra khả năng dùng qua thiết bị dự phòng hoặc tài khoản được phê duyệt.
2. **Mẫu tài liệu dùng lại:** có các mục cố định, trường thời gian UTC, bảng hành động và bằng chứng; không bắt mọi người tự nhớ cấu trúc khi căng thẳng.
3. **Quy tắc đặt mã và đặt tên:** chẳng hạn `INC-YYYYMMDD-NNN | <dịch vụ> | <triệu chứng>`. Mã cần duy nhất trong hệ thống thực tế; ví dụ này chỉ minh họa.
4. **Vai trò và quyền chốt thông tin:** xác định ai có trách nhiệm cập nhật trạng thái, ai phê duyệt quyết định giảm thiểu và ai phát thông báo cho từng nhóm người nhận.
5. **Kênh thay thế:** nếu công cụ tài liệu chính bị ảnh hưởng, dùng một vị trí dự phòng được quy định trước. Thông báo rõ bản nào là **bản đang có hiệu lực**, ghi thời điểm chuyển, sau khi hệ thống hồi phục hợp nhất thay đổi và đóng bản phụ.
6. **Quy tắc bảo mật và lưu trữ:** tách phần được chia sẻ rộng khỏi thông tin nhạy cảm; có chính sách thời hạn giữ log, xử lý dữ liệu cá nhân, cơ chế kiểm toán và phân quyền.

Không cần đợi biết nguyên nhân để tạo tài liệu. Một báo động đủ khả năng dẫn đến điều phối nhiều người hoặc ảnh hưởng đáng kể tới dịch vụ đã là lý do hợp lý để mở bản ghi với trạng thái **đang điều tra**. Ngưỡng kích hoạt cụ thể tuân theo chính sách của tổ chức.

## 4. Cấu trúc tối thiểu của một tài liệu sống

Tài liệu nên có hai lớp: **bảng trạng thái ở đầu** để đọc nhanh và **nhật ký bất biến về mặt lịch sử** ở dưới để kiểm tra lại quá trình. “Bất biến” ở đây nghĩa là không âm thầm sửa sự kiện cũ để làm lịch sử trông hợp lý; các sai sót được chú thích đính chính rõ ràng, tùy khả năng version history của công cụ.

### 4.1. Khối nhận diện và trạng thái hiện tại

Các trường hữu ích gồm:

| Trường | Ý nghĩa và cách ghi |
| --- | --- |
| `Incident ID`, tiêu đề | Mã duy nhất; tên triệu chứng và dịch vụ, tránh khẳng định nguyên nhân chưa được xác minh |
| `Status` | Ví dụ `INVESTIGATING`, `MITIGATING`, `MONITORING`, `RESOLVED`; tổ chức tự định nghĩa workflow cụ thể |
| `Severity` | Mức ưu tiên/ảnh hưởng đang dùng theo chính sách của tổ chức; ghi cả lý do và thời điểm đổi mức |
| `Detected at`, `Declared at` | Thời điểm phát hiện tín hiệu và thời điểm kích hoạt quy trình sự cố; hai mốc có thể khác nhau |
| `Impact window` | Thời gian bắt đầu/kết thúc ảnh hưởng đã biết hoặc ước tính; ghi rõ `chưa xác nhận` nếu chưa đủ dữ liệu |
| `Affected services/users` | Dịch vụ, hành trình người dùng, vùng, tỷ lệ lỗi hoặc phạm vi khách hàng bị tác động |
| `IC`, `Scribe`, `Technical Lead`, `Comms` | Người phụ trách từng vai trò, kênh liên hệ và người thay ca khi có |
| `Last updated`, `Next update` | Thời điểm bản tóm tắt được kiểm chứng lần gần nhất và mốc dự kiến cập nhật tiếp theo |
| `Links` | Kênh xử lý, bridge call, dashboard, ticket, runbook và tài liệu thay thế nếu có |

Nên dùng định dạng thời gian có múi giờ rõ ràng, ví dụ `2026-10-14 14:05 UTC` hoặc ISO 8601 `2026-10-14T14:05:00Z`. Nếu nhóm làm việc tại nhiều múi giờ, **UTC làm chuẩn** giúp tránh lệch timeline; có thể thêm giờ địa phương để tiện đọc. Không ghi `14:05` trần trụi khi dấu thời gian sẽ được dùng đối chiếu log.

Phần **tóm tắt hiện tại** nên trả lời ngắn gọn: hệ thống bị ảnh hưởng thế nào, điều gì đã được xác nhận, đang triển khai biện pháp gì, còn rủi ro nào và lần cập nhật kế tiếp khi nào. Chỉ cập nhật sau khi có tín hiệu hoặc quyết định mới; khi không có tiến triển, vẫn ghi “chưa có thay đổi được xác nhận” và thời điểm đánh giá tiếp.

### 4.2. Các bảng vận hành bên dưới phần tóm tắt

**Timeline**: liệt kê phát hiện, điều tra, hành động, thay đổi trạng thái, cập nhật người dùng và kiểm chứng phục hồi. Ghi thời điểm sự kiện xảy ra (*event time*) tách khỏi thời điểm được nhập vào tài liệu (*recorded time*) nếu hai thời điểm khác nhau.

**Action tracker**: ghi việc cần làm và kết quả mong đợi; một hành động có một người chịu trách nhiệm chính, trạng thái, thời điểm cập nhật và cách xác nhận hoàn thành. Không đánh dấu `DONE` chỉ vì đã chạy một lệnh nếu kết quả chưa được quan sát.

**Decision log**: ghi người quyết định, thời điểm, các lựa chọn được cân nhắc, dữ kiện hỗ trợ, rủi ro và điều kiện đảo ngược. Những quyết định ảnh hưởng lưu lượng, dữ liệu hoặc khả năng khôi phục cần rõ người phê duyệt theo quy trình của tổ chức.

**Hypotheses & evidence**: mỗi giả thuyết có nguồn gốc, dấu hiệu ủng hộ/phản bác, mức tin cậy và cách kiểm tra tiếp. Có thể ghi `CHƯA XÁC NHẬN` thay vì ép mỗi giả thuyết thành `đúng/sai` quá sớm.

**Communications log**: đối tượng nhận, nội dung/tóm tắt đã được duyệt, kênh, thời điểm phát hành, người phụ trách và mốc tiếp theo. Không đưa suy đoán nguyên nhân lên thông báo khách hàng như một sự thật.

**Recovery checks & follow-up**: tiêu chí đo được cho việc khôi phục, kết quả từng kiểm tra, người xác nhận; câu hỏi còn mở, việc cần theo dõi và link postmortem sau khi sự cố kết thúc.

## 5. Phân vai để tài liệu luôn được cập nhật

| Vai trò | Trách nhiệm với tài liệu |
| --- | --- |
| **Incident Commander (IC)** | Chỉ định bản chuẩn, thống nhất mức nghiêm trọng, ưu tiên và trạng thái; yêu cầu cập nhật ở các mốc quyết định; xác nhận thông tin đủ tin cậy trước khi công bố; quyết định bàn giao hoặc kết thúc theo quy trình |
| **Scribe/Incident Recorder** | Duy trì tóm tắt, timeline, action tracker và decision log; ghi nguồn/người phát biểu; nhắc các owner xác nhận; đánh dấu các điểm chưa chắc chắn |
| **Technical Lead/Operations Lead** | Cung cấp quan sát kỹ thuật, đánh giá tác động, đề xuất giảm thiểu và bằng chứng xác nhận; xác nhận hành động kỹ thuật và kết quả thực tế |
| **Communications Lead** | Soạn và gửi thông báo đúng đối tượng, ghi lịch sử đã gửi; căn cứ vào phần trạng thái đã được IC thống nhất |
| **Subject Matter Expert/Action Owner** | Cập nhật tiến độ việc mình nhận, liên kết log/trace/runbook, báo rủi ro và điều kiện kiểm chứng hoàn thành |

Một người có thể kiêm nhiều vai trò trong sự cố nhỏ, nhưng **trách nhiệm phải được nêu rõ**. Nếu Scribe rời ca, IC cần chỉ định người tiếp quản. Nếu chưa có Scribe, IC ghi lại ít nhất các mốc quyết định, hành động và chủ sở hữu ngay khi chúng xảy ra; sau đó bổ sung chi tiết có chú thích thời điểm ghi nhận.

Đừng để việc ghi chép làm chậm thao tác cứu hệ thống. Có thể nói ngắn trong bridge: “Tôi triển khai rollback phiên bản X, bắt đầu 14:13 UTC, kiểm tra lỗi 5xx sau khi xong”; Scribe chịu trách nhiệm ghi, còn owner tập trung thao tác. Những quyết định có rủi ro cao vẫn cần xác nhận theo quy trình vận hành hiện hành.

## 6. Quy trình khởi tạo và sử dụng trong một sự cố

Các mốc dưới đây là **nhịp tham khảo**, không phải SLA bắt buộc. Điều chỉnh theo quy mô đội, mức nghiêm trọng và playbook nội bộ.

| Giai đoạn | Công việc | Kết quả quan sát được |
| --- | --- | --- |
| **Ngay khi kích hoạt ứng phó** | IC hoặc trực vận hành tạo mã sự cố, bản ghi từ template, điền triệu chứng và thời điểm phát hiện; ghim URL trong kênh phối hợp | Mọi người biết bản nào là bản chuẩn |
| **Những phút đầu** | Chỉ định IC/Scribe/Technical Lead; ghi severity tạm thời, các dịch vụ ảnh hưởng, nguồn alert; tạo link dashboard đúng khung thời gian | Phần đầu tài liệu đủ để người mới hiểu tình huống |
| **Trong quá trình điều tra** | Cập nhật giả thuyết và bằng chứng, ghi action owner; liên kết trace/log; chốt từng quyết định giảm thiểu | Không lẫn quan sát với suy đoán, không bỏ sót việc quan trọng |
| **Khi triển khai giảm thiểu** | Ghi điều kiện bắt đầu, rủi ro, phương án quay lui, thời điểm thao tác và phép đo trước/sau | Đánh giá được tác dụng thực tế của biện pháp |
| **Khi theo dõi hồi phục** | Kiểm chứng từng chỉ số, hành trình người dùng và tồn đọng; ghi thời gian ổn định | Có căn cứ để chuyển sang `MONITORING`/`RESOLVED` |
| **Khi bàn giao hoặc kết thúc** | Bổ sung trạng thái, việc chưa xong, owner, thời hạn, bằng chứng; liên kết postmortem | Ca tiếp theo và người phân tích sau sự cố có thể tiếp nối công việc |

Một vòng cập nhật điển hình diễn ra như sau:

```mermaid
flowchart TD
    A[Phát hiện và tạo Incident ID] --> B[Tạo tài liệu chuẩn, gắn kênh phối hợp]
    B --> C[IC và Scribe xác nhận tác động, mức độ, owner]
    C --> D[Thu thập bằng chứng và ghi nhận giả thuyết]
    D --> E[Ra quyết định, phân việc và ghi rõ tiêu chí kiểm chứng]
    E --> F[Thực hiện, đo lại, cập nhật timeline]
    F --> G{Đạt tiêu chí khôi phục?}
    G -- Chưa --> D
    G -- Có --> H[Theo dõi ổn định và xác nhận phạm vi tác động]
    H --> I[Chốt trạng thái, bàn giao bằng chứng cho postmortem]
```

### 6.1. Quy tắc cập nhật trong lúc xử lý

Để tài liệu đáng tin, nhóm cần thống nhất một giao thức ngắn:

1. **Ai có quyền nói gì?** IC chốt trạng thái/mức độ, owner kỹ thuật xác nhận phép đo và hiệu lực thao tác, Comms Lead chịu trách nhiệm phiên bản thông báo. Scribe có thể ghi theo lời các vai trò nhưng phải nêu nguồn và dấu `chờ xác nhận` nếu chưa kiểm tra được.
2. **Cập nhật khi nào?** Ngay sau các mốc như thay severity, xác định ảnh hưởng mới, bắt đầu/kết thúc giảm thiểu, phát hiện rủi ro, khôi phục và bàn giao; ngoài ra dùng nhịp định kỳ phù hợp, ví dụ 10–15 phút khi sự cố đang nóng.
3. **Một bản cập nhật gồm gì?** `thời điểm` → `quan sát/tác động mới nhất` → `hành động và owner` → `điểm chưa rõ` → `mốc cập nhật tiếp theo`.
4. **Nếu dữ liệu mâu thuẫn?** Đánh dấu `đang xác minh`, ghi nguồn của từng quan sát và giao người kiểm tra. Không âm thầm chọn số liệu có vẻ thuận lợi hơn.
5. **Nếu đã viết sai?** Sửa phần tóm tắt hiện tại, thêm dòng “đính chính” trong timeline hoặc lịch sử thay đổi, ghi rõ thời gian và căn cứ; tận dụng lịch sử phiên bản của công cụ.

Một thông điệp ngắn phù hợp cho kênh nội bộ có thể là:

> `14:15 UTC | INVESTIGATING → MITIGATING. Đã xác nhận tỷ lệ HTTP 5xx của checkout tăng tại vùng Singapore; phạm vi người dùng ảnh hưởng đang được đo. Nhóm gateway bắt đầu rollback phiên bản v4.8.2 theo quyết định của IC. Chưa kết luận nguyên nhân gốc. Cập nhật tiếp dự kiến 14:25 UTC. Tài liệu chuẩn: [liên kết nội bộ].`

Thông điệp này xác định được tiến độ nhưng không khẳng định “rollback đã sửa lỗi” trước khi có số liệu. Nếu tổ chức có lịch cập nhật công khai riêng, ghi lịch đó và chủ sở hữu vào communications log.

## 7. Mẫu tài liệu sự cố có thể dùng lại

Đây là **mẫu đề xuất** để điều chỉnh cho quy trình và công cụ cụ thể. Các mục còn thiếu thông tin phải ghi `Chưa xác nhận`, `Đang thu thập` hoặc `Không áp dụng`, tránh tự điền giá trị suy đoán.

```markdown
# INC-<YYYYMMDD-NNN> | <dịch vụ> | <triệu chứng>

**Bản chuẩn:** <URL>; **Trạng thái:** INVESTIGATING
**Severity:** <theo chính sách> (lý do: ...)
**Phát hiện:** <YYYY-MM-DD HH:mm UTC>; **Khai báo sự cố:** <... UTC>
**Cửa sổ ảnh hưởng:** <đã xác nhận/ước tính/chưa rõ>
**IC:** <tên/kênh>; **Scribe:** <...>; **Technical Lead:** <...>
**Comms Lead:** <...>; **Kênh ứng phó/bridge:** <liên kết>
**Cập nhật lần cuối:** <... UTC>; **Cập nhật kế tiếp:** <... UTC>

## Tóm tắt hiện tại
- Triệu chứng và ảnh hưởng tới người dùng: <số liệu, phạm vi, nguồn>
- Những gì đã xác nhận: <1–3 ý, có nguồn>
- Đang làm: <hành động, owner, tình trạng>
- Chưa rõ/rủi ro còn lại: <...>
- Tiêu chí chuyển trạng thái tiếp theo: <...>

## Liên kết tham chiếu
- Dashboard/alert: <URL, khoảng thời gian, bộ lọc>
- Logs/traces: <URL truy vấn, time range>
- Deployment/configuration changes: <URL, phiên bản>
- Runbook: <URL/phiên bản>; Ticket/status page: <URL>

## Timeline (UTC)
| Event time | Recorded time | Sự kiện/quan sát | Loại | Nguồn |
| --- | --- | --- | --- | --- |
| ... | ... | ... | Xác nhận / Chưa xác nhận | ... |

## Hành động
| ID | Việc cần làm / kết quả mong đợi | Owner | Trạng thái | Hạn kiểm tra | Bằng chứng |
| --- | --- | --- | --- | --- | --- |
| A1 | ... | ... | TODO/DOING/DONE/BLOCKED | ... UTC | ... |

## Giả thuyết và kiểm chứng
| Giả thuyết | Dấu hiệu ủng hộ/phản bác | Tin cậy | Kiểm tra tiếp/owner |
| --- | --- | --- | --- |
| ... | ... | Thấp/Vừa/Cao; chưa kết luận | ... |

## Quyết định
| Thời điểm UTC | Quyết định/người chốt | Bằng chứng và lý do | Rủi ro/điều kiện đảo ngược |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

## Nhật ký truyền thông
| Thời điểm UTC | Đối tượng/kênh | Nội dung/link đã phát | Người duyệt/gửi | Lần tiếp |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

## Kiểm chứng khôi phục
| Tiêu chí | Nguồn/khung đo | Kết quả | Owner xác nhận |
| --- | --- | --- | --- |
| ... | ... | PASS/FAIL/CHƯA XÁC NHẬN | ... |

## Bàn giao, việc còn mở và hậu kiểm
- Trạng thái cuối cùng và thời điểm xác nhận: <...>
- Phạm vi, thời gian ảnh hưởng đã biết và độ bất định: <...>
- Công việc còn lại, owner, hạn: <...>
- Bằng chứng cần giữ và quyền truy cập: <...>
- Link postmortem/action items sau sự cố: <...>
```

Mẫu không cần trở thành một biểu mẫu dài buộc điền đủ trước khi cứu hệ thống. Trong những phút đầu, chỉ cần mã sự cố, URL, thời gian, triệu chứng, người phụ trách, tình trạng hiện tại và link bằng chứng đầu tiên. Các bảng còn lại được điền dần khi dữ liệu xuất hiện.

## 8. Cách ghi dữ kiện, giả thuyết, quyết định và bằng chứng

Một tài liệu có nhiều chữ nhưng thiếu nguồn sẽ làm giảm chất lượng điều tra. Mỗi thông tin quan trọng cần trả lời được: **Ai quan sát? Dựa trên nguồn nào? Ở khoảng thời gian nào? Đã xác nhận đến mức nào?**

### 8.1. Bốn loại phát biểu cần phân biệt

| Loại | Ví dụ đúng cách | Rủi ro nếu viết nhập nhằng |
| --- | --- | --- |
| **Dữ kiện đã xác nhận** | “Dashboard `checkout`, vùng Singapore, cửa sổ 14:05–14:10 UTC, ghi nhận 5xx trung bình 29% (link truy vấn)” | Số liệu thiếu cửa sổ/bộ lọc khó tái kiểm chứng |
| **Giả thuyết** | “Có thể bản triển khai v4.8.2 làm tăng timeout; cần so sánh trace và cấu hình trước/sau deploy” | Tương quan theo thời gian bị biến thành kết luận nguyên nhân |
| **Hành động** | “A3 – Hà kiểm tra trace timeout ở gateway, cập nhật trước 14:18 UTC” | Nhiệm vụ không owner hoặc không có kết quả mong đợi |
| **Quyết định** | “14:13 UTC, IC duyệt rollback; căn cứ: tỷ lệ lỗi tăng sau deploy, có đường quay lại đã kiểm tra; rủi ro: mất tính năng mới” | Sau này không hiểu vì sao chọn biện pháp và ai chịu trách nhiệm |

Mức `Thấp/Vừa/Cao` cho giả thuyết là thang định tính để ưu tiên kiểm tra, **không phải xác suất định lượng** và không thay thế bằng chứng. Ghi cả dữ kiện phản bác một giả thuyết để tránh thiên kiến xác nhận. Khi giả thuyết bị loại, giữ dấu vết kết quả kiểm tra; đó là tri thức hữu ích cho postmortem.

### 8.2. Bằng chứng phải tái kiểm tra được

Ví dụ một danh mục bằng chứng tốt:

| ID | Loại | Nguồn và phạm vi | Thu thập lúc (UTC) | Mức truy cập và mục đích |
| --- | --- | --- | --- | --- |
| E1 | Dashboard | Tỷ lệ HTTP 5xx `checkout`, `region=sg`, 13:50–14:40 UTC, link truy vấn cố định | 14:10 | Nội bộ; đo tác động và hồi phục |
| E2 | Distributed trace | Nhóm trace mẫu của request lỗi, link truy vấn có cùng time range; ID nhạy cảm đã che nếu xuất báo cáo | 14:12 | Hạn chế theo phân quyền; kiểm tra điểm timeout |
| E3 | Lịch sử triển khai | Bản v4.8.2 tại 14:01 UTC và rollback về v4.8.1 tại 14:20 UTC, link hệ thống deploy | 14:23 | Nội bộ; so sánh thay đổi và thời điểm |
| E4 | Synthetic checks | Kết quả kiểm thử luồng checkout theo vùng, 14:24–14:34 UTC, link job | 14:35 | Nội bộ; xác nhận giao dịch đầu cuối |

Tùy hệ thống, một URL dashboard có thể hiển thị dữ liệu thay đổi do downsampling, thay đổi retention hoặc khác quyền truy cập. Vì vậy, nếu cần giữ bằng chứng cho hậu kiểm, lưu **truy vấn, bộ lọc, khung thời gian, đơn vị, nhãn phiên bản và thời điểm thu thập**; kèm ảnh chụp hoặc bản export được phép lưu trữ. Không đưa token, cookie, mật khẩu, request body chứa dữ liệu cá nhân hoặc log chứa thông tin khách hàng vào trang được chia sẻ rộng. Khi cần lưu chi tiết nhạy cảm, dùng kho bằng chứng có quyền truy cập phù hợp và liên kết có kiểm soát.

Một timeline có tính kiểm toán tốt tránh các câu như “hồi nãy CPU lên cao” hoặc “sau đó đã sửa”. Hãy ghi `event time`, `recorded time`, vùng ảnh hưởng và đường dẫn. Nếu biết sự kiện lúc 14:05 nhưng tới 14:12 mới phát hiện, ghi cả hai mốc để tránh tưởng đội phản ứng từ 14:05.

### 8.3. Quy tắc sửa dữ liệu khi phát hiện ghi nhầm

Ví dụ ban đầu tài liệu ghi “toàn bộ người dùng bị ảnh hưởng”, sau đó dashboard theo region cho thấy chỉ có một vùng. Phần **tóm tắt hiện tại** được sửa thành “đã xác nhận ảnh hưởng tại vùng Singapore; các vùng còn lại chưa thấy tỷ lệ lỗi tăng trong khung quan sát”. Timeline thêm dòng: `14:18 UTC — Đính chính nhận định ban đầu về phạm vi; căn cứ E1`. Lịch sử này thể hiện quá trình cải thiện độ chính xác, không phải một lỗi cần che giấu.

## 9. Ví dụ xuyên suốt: tỷ lệ lỗi tăng sau triển khai

Tình huống **giả định**: dịch vụ `checkout-api` tại vùng Singapore có tỷ lệ HTTP 5xx tăng sau một lần triển khai. Đội kích hoạt quy trình ứng phó và dùng `INC-20261014-002` làm bản ghi chuẩn. Các thời gian và số đo sau đây chỉ phục vụ học tập, không phải dữ liệu sản xuất.

### 9.1. Tóm tắt hiện tại tại thời điểm 14:15 UTC

> **INC-20261014-002 | checkout-api | HTTP 5xx tăng**  
> **Trạng thái:** `MITIGATING` · **Severity:** `SEV-2` (giả định theo chính sách nội bộ)  
> **Ảnh hưởng đã xác nhận:** tỷ lệ 5xx `checkout-api` ở `region=sg` trung bình khoảng 29% trong 14:05–14:10 UTC; cần tiếp tục đo tổng số request/giao dịch thất bại.  
> **Đã biết:** triển khai v4.8.2 hoàn tất 14:01 UTC; trace mẫu cho thấy timeout ở đường gọi phụ trợ. Chưa có đủ bằng chứng để khẳng định deploy là nguyên nhân gốc.  
> **Đang làm:** nhóm gateway thực hiện rollback về v4.8.1, do IC phê duyệt lúc 14:13 UTC.  
> **Rủi ro:** lưu lượng có thể chưa trở về bình thường sau rollback; cần kiểm tra queue/backlog và giao dịch đầu cuối.  
> **Cập nhật kế tiếp:** 14:25 UTC. **Bằng chứng:** E1, E2, E3.

Phần tóm tắt này có giá trị vì chỉ ra điều đã quan sát và việc sắp diễn ra, thay vì viết “nguyên nhân là deploy, đang sửa”. Dù rollback thành công về thao tác, sự cố vẫn chưa được xem là khôi phục.

### 9.2. Timeline minh họa

| Event time (UTC) | Recorded time (UTC) | Diễn biến | Bằng chứng/trạng thái |
| --- | --- | --- | --- |
| 14:01 | 14:08 | Hệ thống deploy ghi nhận triển khai `gateway v4.8.2` hoàn tất | E3; xác nhận từ hệ thống deploy |
| 14:05 | 14:06 | Alert phát hiện lỗi 5xx tăng bất thường ở `checkout-api`, vùng Singapore | E1; đã xác nhận có tăng lỗi |
| 14:07 | 14:07 | IC mở tài liệu và chỉ định Scribe; phân loại tạm `SEV-2` | Nhật ký Incident Command |
| 14:10 | 14:12 | Trace mẫu ghi nhận timeout trên đường gọi phụ trợ | E2; chưa kết luận nguyên nhân |
| 14:13 | 14:14 | IC đồng ý rollback với phương án quay lại v4.8.2 nếu xuất hiện rủi ro khác | Decision D1 |
| 14:20 | 14:21 | Hệ thống deploy xác nhận rollback về v4.8.1 hoàn tất | E3; mới xác nhận **thao tác**, chưa xác nhận **khôi phục** |
| 14:24 | 14:25 | Tỷ lệ 5xx giảm dưới ngưỡng mục tiêu 1% và bắt đầu cửa sổ theo dõi ổn định | E1; chuyển `MONITORING` sau khi IC xác nhận |
| 14:32 | 14:33 | Kiểm tra backlog/queue không còn tồn đọng bất thường | Dashboard hàng đợi; đã xác nhận |
| 14:34 | 14:35 | 5xx dưới 1% liên tục 10 phút; kiểm thử giao dịch đầu cuối thành công | E1 và E4; đạt tiêu chí kiểm chứng |
| 14:35 | 14:36 | IC xác nhận `RESOLVED`; giữ việc điều tra nguyên nhân cho postmortem | Quyết định D2 và báo cáo kết thúc |

Mốc bắt đầu ảnh hưởng và số người dùng thực tế bị tác động vẫn có thể cần điều tra sau khi khôi phục. Không suy ra thời điểm ảnh hưởng chỉ từ thời điểm deploy; dựa trên telemetry và dữ liệu giao dịch. Trong ví dụ này, thời điểm phát hiện tăng lỗi 14:05 UTC **không tự động là** thời điểm request đầu tiên thất bại.

### 9.3. Hành động và quyết định minh họa

| ID | Nội dung | Owner | Trạng thái lúc 14:15 UTC | Kiểm chứng hoàn thành |
| --- | --- | --- | --- | --- |
| A1 | Rollback gateway về v4.8.1 | Gateway Lead | `DOING` | Hệ thống deploy ghi nhận đúng phiên bản trên các instance mục tiêu |
| A2 | Kiểm tra 5xx, độ trễ và tỷ lệ giao dịch thành công trước/sau rollback | On-call SRE | `DOING` | Biểu đồ có cùng region, route, khung thời gian; đạt ngưỡng và ổn định |
| A3 | Kiểm tra queue/backlog và các request đã lỗi cần bù trừ | Payments SME | `TODO` | Không còn tồn đọng bất thường hoặc đã có kế hoạch xử lý rõ owner |
| A4 | Phát thông tin nội bộ đã được IC xác nhận | Comms Lead | `TODO` | Có link hoặc mã thông điệp đã gửi, ghi thời điểm và người duyệt |

**Quyết định D1, 14:13 UTC:** IC duyệt rollback v4.8.2 về v4.8.1 vì đây là biện pháp có thể đảo ngược đã được đội gateway đánh giá, trong bối cảnh lỗi tăng ngay sau thay đổi. Giả thuyết deploy gây lỗi **chưa được xác nhận**; mục tiêu trước mắt là giảm tác động. Rủi ro được ghi nhận: mất chức năng mới của v4.8.2, phải theo dõi tính tương thích và queue. Điểm kiểm chứng: trạng thái triển khai, chỉ số 5xx, synthetic checks và backlog. Tất cả liên kết về E1–E4.

**Quyết định D2, 14:35 UTC:** IC xác nhận đóng giai đoạn ứng phó chủ động sau khi lỗi dưới ngưỡng 1% liên tục 10 phút, synthetic checkout thành công và backlog không còn bất thường. Vẫn tạo mục follow-up xác định nguyên nhân gốc và đánh giá giao dịch thất bại. Quyết định đóng không đồng nghĩa kết luận chắc chắn về nguyên nhân.

### 9.4. Bài học rút ra từ ví dụ

- Sự kiện “rollback hoàn tất” khác sự kiện “người dùng đã sử dụng dịch vụ bình thường”. Phần *recovery checks* phải chứng minh điều thứ hai.
- Động thái deploy trước sự cố là một bằng chứng về thời gian, chưa đủ chứng minh quan hệ nhân quả.
- Việc giữ cả giả thuyết lẫn dữ kiện phản bác giúp postmortem xem lại lập luận mà không quy lỗi cá nhân.
- IC, người vận hành và Comms Lead có thể đọc cùng một tóm tắt nhưng dùng phần dữ liệu phù hợp với nhiệm vụ của mình.

## 10. Điều kiện để chuyển sang theo dõi và xác nhận khôi phục

Đặt tiêu chí kiểm chứng **trước hoặc ngay khi thực hiện hành động giảm thiểu** sẽ giảm nguy cơ tự tuyên bố thành công. Một tập điều kiện tham khảo cho dịch vụ API gồm:

| Lớp kiểm chứng | Câu hỏi | Ví dụ phép đo |
| --- | --- | --- |
| Hạ tầng/triển khai | Phiên bản và cấu hình mục tiêu đã áp dụng đủ chưa? | Trạng thái deploy trên mọi instance, số pod healthy |
| Chỉ số dịch vụ | Lỗi, độ trễ và lưu lượng đã trở về ngưỡng cho phép chưa? | HTTP 5xx, p95 latency, request rate theo vùng/route |
| Trải nghiệm người dùng | Luồng quan trọng có chạy trọn vẹn không? | Synthetic transaction, canary và xác nhận từ support nếu phù hợp |
| Dữ liệu/tồn đọng | Có request mất, job treo, queue tăng hay giao dịch cần đối soát không? | Backlog, dead-letter queue, trạng thái xử lý bù trừ |
| Duy trì ổn định | Các chỉ số có ổn định đủ lâu để tránh hồi phục giả không? | Cửa sổ quan sát theo runbook, ví dụ 10 phút nếu được phê duyệt |

Ngưỡng “dưới 1% trong 10 phút” ở ví dụ trên **chỉ là giả định**; trên thực tế dùng SLO, đường cơ sở và runbook đã được phê duyệt. Nếu kết quả kiểm thử trái ngược giữa các vùng, ghi rõ vùng chưa đạt và tiếp tục điều phối. Việc chuyển `MONITORING` hay `RESOLVED` theo thẩm quyền của IC và quy trình của tổ chức, có người xác nhận và dấu thời gian.

Khi phát hiện hậu quả tồn đọng (ví dụ giao dịch cần đối soát), cần ghi phạm vi, rủi ro và người tiếp tục xử lý. Một số tổ chức duy trì incident mở đến khi phần tác động này được giải quyết; tổ chức khác chuyển thành công việc theo dõi độc lập. Dù cách nào, tài liệu phải thể hiện chính xác điều còn mở thay vì ghi “không còn vấn đề” khi chưa có bằng chứng.

## 11. Bàn giao ca, truyền thông và hậu kiểm

### 11.1. Gói bàn giao một màn hình

Một Scribe mới hoặc IC nhận ca cần thấy ngay:

- **Trạng thái và tác động hiện tại** (đã xác nhận đến đâu, số liệu cập nhật lúc nào).
- **Ba ưu tiên tiếp theo**, owner và thời hạn/điểm kiểm tra; điểm đang chặn hoặc cần phê duyệt.
- **Những quyết định đã chốt**, điều kiện đảo ngược và liên kết bằng chứng liên quan.
- **Những rủi ro hoặc giả thuyết chưa xác minh**, đặc biệt là điều có thể làm tái phát sự cố.
- **Lịch truyền thông sắp tới**, người duyệt/gửi và kênh liên hệ.

Người giao ca cập nhật phần đầu tài liệu, người nhận ca đọc lại các mục hành động và xác nhận nhận quyền điều phối trên kênh ứng phó. Nếu dùng kênh dự phòng do lỗi công cụ chính, phải ghi rõ bản ghi nào đang hiệu lực và thời điểm hợp nhất trở lại để tránh tình trạng hai nguồn trạng thái khác nhau.

### 11.2. Kết nối với truyền thông khẩn cấp

Không phải mọi nội dung kỹ thuật đều nên chia sẻ với mọi đối tượng. Phần sự thật chung vẫn là cùng một bộ dữ kiện; **cách diễn đạt, mức chi tiết và quyền truy cập** khác nhau:

| Đối tượng | Thông tin cần thiết | Điều cần tránh |
| --- | --- | --- |
| Đội ứng phó | Triệu chứng, bằng chứng kỹ thuật, hành động, rủi ro, owner | Ngôn ngữ khẳng định quá sớm hoặc log không có ngữ cảnh |
| Lãnh đạo/đơn vị liên quan | Mức tác động, ưu tiên, quyết định cần hỗ trợ, mốc cập nhật | Số liệu không có nguồn hoặc ETA khôi phục chưa kiểm chứng |
| Khách hàng | Chức năng bị ảnh hưởng, tình trạng xử lý, giải pháp tạm nếu có, lịch cập nhật | Chi tiết nhạy cảm, quy kết nguyên nhân chưa xác nhận, lời hứa thời gian thiếu căn cứ |

Communications log không chỉ là nơi dán bản nháp. Cần phân biệt **đã gửi**, **đang duyệt** và **dự kiến gửi**, cùng thời điểm, người chịu trách nhiệm và bản nội dung chính thức. Nếu gửi thông tin sai, ghi bản đính chính và người nhận để bảo đảm người đọc không tiếp tục dựa trên phiên bản lỗi thời.

### 11.3. Dữ liệu đầu vào cho postmortem không đổ lỗi

Sau khi khôi phục, tài liệu là nguyên liệu để dựng timeline và phân tích hệ thống: alert có phát hiện sớm không, quyết định có đủ dữ kiện không, runbook có hỗ trợ không, vì sao hàng rào kỹ thuật không chặn được tác động. Khi viết hậu kiểm, tránh các kết luận như “kỹ sư A gây ra sự cố” nếu chưa phân tích ngữ cảnh và điều kiện hệ thống. Một diễn đạt có ích hơn là: “Quy trình triển khai chưa kiểm tra ràng buộc timeout ở tuyến phụ trợ, khiến thay đổi có thể đi vào sản xuất mà không phát hiện sai khác”. Kết luận đó vẫn phải được đối chiếu bằng chứng; tài liệu live **không tự động xác lập root cause**.

Tại thời điểm kết thúc ứng phó, đóng băng hoặc lưu phiên bản các thông tin cốt lõi, giữ link đến bằng chứng theo thời hạn retention, ghi owner cho mọi hành động cải tiến và link postmortem. Khi tài liệu và postmortem khác nhau do tìm ra dữ kiện mới, postmortem nên chỉ rõ điều đã được điều chỉnh và bằng chứng bổ sung.

## 12. Các lỗi thường gặp và cách khắc phục

| Dấu hiệu | Hệ quả | Cách sửa |
| --- | --- | --- |
| Mỗi nhóm giữ một bản ghi riêng không có link chuẩn | Trạng thái xung đột và khó bàn giao | Ghim một URL chuẩn; các bản khác trỏ về đó, ghi quy tắc chuyển sang bản dự phòng |
| Tài liệu chỉ gồm lịch sử chat dán lại | Người đọc không biết tình trạng hiện giờ | Giữ khối “Tóm tắt hiện tại” ở đầu và cập nhật sau mỗi mốc quan trọng |
| Viết “đã tìm thấy nguyên nhân” chỉ vì lỗi xuất hiện sau deploy | Lập luận dễ sai, ảnh hưởng quyết định | Chuyển sang giả thuyết và liệt kê bằng chứng kiểm chứng/phản bác |
| Quyết định không có owner hoặc thời gian | Không thể truy trách nhiệm vận hành hay đánh giá hiệu quả | Bổ sung IC/người quyết định, thời điểm, lý do, điều kiện quay lui |
| Bằng chứng là ảnh chụp mất nhãn trục, không biết khung giờ | Khó tái hiện quan sát | Lưu link truy vấn, bộ lọc, múi giờ, đơn vị đo và thời điểm thu thập |
| Lệnh giảm thiểu thành công nên đóng incident ngay | Người dùng có thể vẫn bị ảnh hưởng | Xác nhận chỉ số, luồng người dùng, dữ liệu tồn đọng và cửa sổ ổn định |
| Dán log có token/PII lên trang chia sẻ rộng | Rò rỉ thông tin nhạy cảm | Giữ bản nhạy cảm ở kho được phân quyền, chỉ đưa metadata/link an toàn |
| Không ghi lại đính chính | Lịch sử trông mâu thuẫn, khó tin cậy | Sửa trạng thái hiện tại và thêm dòng đính chính có thời gian/bằng chứng |
| Không có người ghi chép khi IC đổi ca | Quyết định và hành động bị thất lạc | Chỉ định Scribe hoặc người kiêm nhiệm; dùng gói bàn giao đã chuẩn hóa |

## 13. Bài tập thực hành: từ chat rời rạc thành bản ghi chuẩn

Bạn là Scribe cho một tình huống mô phỏng. Nhóm nhận được bốn tin nhắn:

```text
09:02 UTC | Monitor: báo động tỷ lệ lỗi checkout tăng ở region=sg.
09:05 UTC | Kỹ sư B: "Hình như lỗi xuất hiện sau deploy 08:58".
09:07 UTC | Kỹ sư C: "Tôi có thể rollback, cần IC chốt".
09:10 UTC | IC: "Cho phép rollback; kiểm tra 5xx và synthetic checkout sau đó".
```

Yêu cầu thực hành:

1. Mở một bản ghi với mã duy nhất, trạng thái `MITIGATING`, `Detected at = 09:02 UTC`, IC và Scribe giả định, link tài liệu chuẩn.
2. Viết tóm tắt hiện tại 4–5 câu, **không** gọi deploy là root cause và **không** coi rollback đã hoàn thành.
3. Thêm bốn dòng timeline, ghi rõ tin nào là quan sát được xác nhận, tin nào là giả thuyết và tin nào là quyết định.
4. Tạo hành động có owner riêng cho thao tác rollback và đo lại chỉ số; bổ sung tiêu chí để có thể chuyển `MONITORING`.
5. Tạo hai mục bằng chứng còn phải lấy: lịch sử deploy và dashboard 5xx có khung giờ/bộ lọc; ghi `chưa thu thập` thay vì bịa URL.

**Gợi ý tự kiểm tra:** người chưa tham gia cuộc gọi có đọc bản ghi và trả lời được “vấn đề gì đang xảy ra, ai làm gì tiếp, quyết định nào đã chốt, lấy dữ liệu ở đâu và bao giờ có cập nhật mới” hay không? Nếu không, phần tóm tắt hoặc action tracker cần chỉnh lại.

## 14. Tiêu chí đánh giá một tài liệu sự cố tốt

Trước khi bàn giao hoặc đưa vào postmortem, kiểm tra các câu hỏi sau:

- **Dễ tìm:** có Incident ID, một URL chuẩn, kênh phối hợp và quyền truy cập thực tế cho người cần tham gia?
- **Dễ hiểu:** phần đầu nêu đúng mức ảnh hưởng, trạng thái, hành động đang làm và thời điểm cập nhật gần nhất?
- **Có trách nhiệm:** quyết định và hành động quan trọng đều có owner, mốc thời gian và kết quả mong đợi?
- **Có bằng chứng:** các số liệu quan trọng có nguồn gốc, bộ lọc, khoảng thời gian, múi giờ và khả năng tái kiểm tra?
- **Trung thực về độ bất định:** giả thuyết được đánh dấu rõ, nhận định sai được đính chính và chưa kết luận nguyên nhân khi chưa đủ dữ liệu?
- **Chứng minh phục hồi:** trạng thái kết thúc dựa trên phép đo dịch vụ, luồng người dùng và kiểm tra tồn đọng phù hợp, có người xác nhận?
- **Dùng được sau sự cố:** timeline và decision log đủ để dựng lại diễn biến, biết việc còn mở và dẫn tới postmortem?
- **An toàn:** thông tin nhạy cảm được bảo vệ, lịch sử tài liệu và thời hạn lưu giữ phù hợp chính sách?

**Ghi nhớ:** chất lượng tài liệu sự cố không đo bằng số trang. Một tài liệu tốt giúp người đang trực **hành động ngay với thông tin mới nhất**, đồng thời để lại **chuỗi bằng chứng và quyết định có thể kiểm tra** cho người nhận ca và đội cải tiến độ tin cậy. Trong thực hành Incident Command, đó là điểm kết nối giữa điều phối tác nghiệp, truyền thông có trách nhiệm, xác nhận phục hồi và học hỏi sau sự cố.
