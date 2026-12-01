# Tuyên bố sự cố và tạo định danh thống nhất

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **cảnh báo**, **sự cố dịch vụ** và **quyết định tuyên bố sự cố**.
2. Dựa trên ảnh hưởng thực tế hoặc nguy cơ có cơ sở để quyết định khi nào kích hoạt quy trình ứng phó, kể cả khi chưa biết nguyên nhân.
3. Tạo một **mã sự cố duy nhất, ổn định**; gắn mã đó với kênh điều phối, nhật ký diễn biến, thông báo và postmortem.
4. Ghi một bản tuyên bố ngắn, có thể kiểm chứng; chỉ định người điều phối và hướng dẫn nhóm ứng phó bước đầu.
5. Xử lý đúng các tình huống thường gặp: cảnh báo trùng, nhiều nhóm cùng phát hiện, thay đổi mức độ nghiêm trọng, gộp hoặc tách sự cố.

Bài học thuộc chủ đề **Điều phối ứng phó** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**: quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông, postmortem không đổ lỗi, cải tiến runbook và diễn tập.

## 1. Tuyên bố sự cố thực chất là gì?

**Tuyên bố sự cố (incident declaration)** là quyết định chính thức rằng một hiện tượng đang hoặc có khả năng làm suy giảm dịch vụ đủ đáng kể để kích hoạt cơ chế ứng phó phối hợp. Thời điểm tuyên bố là một sự kiện trong dòng thời gian vận hành; sau đó nhóm xác lập người chỉ huy, nơi cập nhật thông tin, quy tắc trao đổi và nhịp đánh giá tiếp theo.

Cần phân biệt ba khái niệm:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Tín hiệu/cảnh báo (alert)** | Hệ thống giám sát phát hiện gì? | Tỷ lệ phản hồi HTTP 5xx tăng vượt ngưỡng trong 3 phút. |
| **Sự cố (incident)** | Dịch vụ và người dùng đang bị hoặc có nguy cơ bị ảnh hưởng như thế nào? | Một nhóm khách hàng không thể hoàn tất thanh toán. |
| **Tuyên bố sự cố (declaration)** | Tổ chức có kích hoạt điều phối và theo dõi chính thức không? | On-call tuyên bố `SEV-2`, cấp mã `INC-20260416-0042` và mở kênh điều phối. |

Một cảnh báo có thể là nhiễu và không trở thành sự cố; ngược lại, một sự cố có thể được phát hiện từ hỗ trợ khách hàng hoặc người dùng trước khi monitoring cảnh báo. **Không cần biết nguyên nhân gốc mới được tuyên bố.** Ghi “đang điều tra” là chính xác hơn việc suy đoán tác nhân.

Tuyên bố kịp thời giúp giải quyết ba vấn đề: nhiều người cùng xử lý nhưng không có đầu mối; thông tin nằm rải rác qua nhiều cuộc trò chuyện; và thời điểm ra quyết định bị mất khiến việc điều tra, truyền thông, đánh giá sau sự cố thiếu dữ kiện.

## 2. Khi nào cần tuyên bố?

Quy tắc cụ thể phải lấy từ chính sách severity, SLO/SLA và runbook của tổ chức. Khi chưa có một ngưỡng tuyệt đối, người trực cần cân nhắc đồng thời **mức ảnh hưởng, tốc độ lan rộng, độ chắc chắn của tín hiệu và nhu cầu phối hợp**.

### 2.1. Tín hiệu thường đủ mạnh để kích hoạt đánh giá ngay

| Tình huống | Dấu hiệu cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Chức năng chính ngừng hoạt động | Đăng nhập, thanh toán hoặc API thiết yếu không thành công trên nhiều phiên | Đánh giá phạm vi, tuyên bố sớm nếu ảnh hưởng đang diễn ra. |
| Suy giảm rõ rệt về độ tin cậy | Lỗi, độ trễ, backlog hoặc tỷ lệ timeout tăng; SLO bị đốt nhanh | So sánh baseline, vùng ảnh hưởng và nhu cầu hành động khẩn. |
| Nguy cơ lan rộng | Thành phần dùng chung, control plane, DNS hoặc cơ sở dữ liệu chính có dấu hiệu bất ổn | Có thể tuyên bố trước khi tất cả người dùng bị ảnh hưởng, nếu nguy cơ có cơ sở. |
| Báo cáo từ người dùng hoặc hỗ trợ | Nhiều phản ánh độc lập cùng thời điểm về một hành vi lỗi | Xác minh tối thiểu bằng request, trace, log hoặc kiểm tra chức năng. |
| Sự kiện an ninh hoặc mất toàn vẹn dữ liệu | Nghi ngờ rò rỉ, sửa sai dữ liệu hoặc truy cập trái phép | Kích hoạt kênh và quy trình an ninh hạn chế quyền truy cập; không công khai chi tiết nhạy cảm. |
| Một cảnh báo đơn lẻ, không có bằng chứng ảnh hưởng | Spike ngắn trên một pod và tự phục hồi | Theo dõi theo runbook; chưa nhất thiết phải tuyên bố. |

Các dấu hiệu ở bảng trên là **ví dụ để ra quyết định**, không phải ngưỡng bắt buộc cho mọi dịch vụ. Độ tin cậy của một báo cáo chưa hoàn hảo không phải lý do mặc định để trì hoãn khi ảnh hưởng tiềm tàng lớn.

### 2.2. Đừng nhầm “tuyên bố” với “phân cấp severity”

Tuyên bố trả lời **có mở một sự cố được quản lý chính thức không**. Severity trả lời **mức độ ưu tiên ứng phó hiện tại ra sao**. Severity ban đầu là đánh giá có thể điều chỉnh; mã sự cố vẫn giữ nguyên khi chuyển cấp.

Một ví dụ về cách phân cấp minh họa:

| Mức | Đặc điểm ảnh hưởng | Nhịp điều phối điển hình |
| --- | --- | --- |
| `SEV-1` | Dịch vụ quan trọng ngừng trên diện rộng, thiệt hại hoặc rủi ro nghiêm trọng | Huy động Incident Commander và các nhóm thiết yếu ngay; cập nhật thường xuyên. |
| `SEV-2` | Chức năng quan trọng suy giảm đáng kể nhưng chưa mất hoàn toàn trên diện rộng | Thành lập nhóm phối hợp, xác định phương án giảm thiểu và cập nhật theo lịch. |
| `SEV-3` | Ảnh hưởng giới hạn, có phương án tránh lỗi, rủi ro kiểm soát được | Đầu mối xử lý rõ ràng; có thể dùng quy trình nhẹ hơn. |

**Lưu ý:** Tên cấp độ, thời gian phản hồi và điều kiện kích hoạt là chính sách nội bộ của từng tổ chức. Không suy ra các con số cố định từ bảng minh họa này.

Có thể dùng ba câu hỏi để quyết định nhanh:

1. Người dùng hoặc mục tiêu vận hành quan trọng đang bị ảnh hưởng hay có nguy cơ đáng tin cậy không?
2. Cần nhiều nhóm, điều phối ưu tiên, liên lạc tập trung hoặc cơ chế khẩn cấp để giảm thiểu không?
3. Nếu chờ thêm một khoảng thời gian ngắn để “chắc chắn”, thiệt hại hoặc thời gian khôi phục có thể tăng đáng kể không?

Nếu câu trả lời cho câu 1 và một trong hai câu còn lại là “có”, nên ưu tiên tuyên bố theo quyền hạn của on-call, ngay cả khi severity mới là tạm thời. Nếu chưa rõ, người trực ghi nhận giả định, tham vấn nhanh người chỉ huy dự phòng và đặt mốc đánh giá lại; tránh để tình trạng “đang xem” kéo dài vô thời hạn.

## 3. Ai có quyền tuyên bố và ai điều phối?

Cần quy định **người có quyền ra quyết định khi đang trực**, không để sự cố mắc kẹt vì phải chờ một cấp quản lý không trực tuyến. Một mô hình tham khảo:

| Vai trò | Trách nhiệm ở thời điểm tuyên bố |
| --- | --- |
| **Người phát hiện / on-call** | Thu thập bằng chứng tối thiểu, đánh giá sơ bộ, tuyên bố theo chính sách hoặc chuyển cho người có thẩm quyền, cấp/gắn mã sự cố. |
| **Incident Commander (IC)** | Nhận điều phối, chốt mục tiêu ưu tiên, phân công vai trò, duy trì nhịp cập nhật và các quyết định lớn. |
| **Operations Lead** | Dẫn dắt điều tra, cô lập ảnh hưởng, thực hiện phương án giảm thiểu theo phạm vi được IC thống nhất. |
| **Communications Lead** | Duy trì thông báo nội bộ; phối hợp thông điệp đối ngoại theo quy trình phê duyệt hiện hành. |
| **Scribe / người ghi nhật ký** | Ghi mốc thời gian, dữ kiện, quyết định, người chịu trách nhiệm và liên kết chứng cứ. |

Trong sự cố nhỏ, một người có thể tạm kiêm nhiều vai trò; **phải nói rõ đang kiêm vai nào** và bàn giao khi người phù hợp tham gia. Người tuyên bố ban đầu không nhất thiết là IC suốt sự cố.

Nếu IC chưa nhận bàn giao, người on-call hoặc người được quy định trong runbook giữ vai trò điều phối tạm thời. Việc chờ xác nhận vai trò không được làm mất bản ghi tuyên bố.

## 4. Định danh thống nhất: một sự cố, một mã chuẩn

### 4.1. Tại sao cần mã sự cố ổn định?

Trong cùng một sự kiện, monitoring có alert ID, hệ thống ticket có issue ID, chat có channel ID, còn status page có incident ID riêng. Tất cả có thể tồn tại nhưng **không nên cạnh tranh làm mã sự cố chuẩn**.

Mã sự cố chuẩn (canonical incident ID) là khóa dùng để liên kết:

- Bản ghi tuyên bố và severity qua các lần cập nhật.
- Kênh Incident Command, đường dẫn cuộc họp, ticket, dashboard, log và timeline.
- Thông báo trạng thái, lịch sử giảm thiểu, xác nhận khôi phục.
- Báo cáo postmortem, action items và diễn tập tái hiện về sau.

Ví dụ quy ước **minh họa**: `INC-YYYYMMDD-NNNN`, trong đó `YYYYMMDD` là ngày **theo UTC** khi cấp mã và `NNNN` là số thứ tự do hệ thống cấp phát tập trung trong ngày.

`INC-20260416-0042` có thể mang tiêu đề ngắn “Tăng lỗi thanh toán tại vùng Đông Nam Á”. **Mã là khóa ổn định; tiêu đề là mô tả có thể sửa khi hiểu rõ ảnh hưởng hơn.** Không đưa nguyên nhân giả định, email, số điện thoại, tên người dùng hay dữ liệu bí mật vào mã hoặc tên kênh công khai.

Quy ước ngày, tiền tố và độ dài có thể khác nhau giữa các tổ chức; điều quan trọng là **tính duy nhất, bất biến, dễ tìm và nhất quán trên các công cụ**.

### 4.2. Cách cấp phát mã tránh trùng

Quy trình an toàn:

1. **Tra cứu bản ghi đang mở** theo khoảng thời gian, dịch vụ và triệu chứng để tránh cấp hai mã cho cùng một sự cố.
2. Nếu chưa có sự cố tương ứng, yêu cầu **registry/incident-management tool** tạo bản ghi và cấp mã bằng thao tác nguyên tử. Một bộ đếm trong bộ nhớ máy cá nhân hoặc chỉ ghép timestamp không bảo đảm duy nhất khi nhiều người cùng thực hiện.
3. Dùng cơ chế chống cấp trùng khi retry nếu công cụ hỗ trợ (chẳng hạn `idempotency_key` gắn với cùng một yêu cầu tạo).
4. Sao chép mã chuẩn vào tiêu đề thông báo, ticket, kênh điều phối và timeline; gắn liên kết hai chiều từ các công cụ về bản ghi gốc.
5. Khi hai nhóm đồng thời tuyên bố, thống nhất một bản ghi làm **canonical** và ghi `duplicate_of`/`merged_into` trên bản ghi còn lại. Giữ lịch sử và liên kết chuyển hướng, không âm thầm xóa dấu vết.

Một biểu thức kiểm tra hình thức nếu hệ thống chọn đúng quy ước ở trên:

```regex
^INC-[0-9]{8}-[0-9]{4}$
```

Biểu thức chỉ xác minh **định dạng**, không chứng minh mã đã được cấp phát, duy nhất hoặc hợp lệ trong registry.

Khi registry không khả dụng, mở kênh khẩn và dùng mã **tạm** đã ghi rõ nguồn và người cấp (ví dụ `TEMP-payments-oncall-20260416T0212Z`). Khi hệ thống hoạt động trở lại, cấp mã chuẩn, ghi quan hệ “mã tạm → mã chuẩn”, cập nhật liên kết và giữ alias để tra cứu. Không tự chế số thứ tự chính thức có nguy cơ va chạm.

### 4.3. Các trường tối thiểu của bản ghi sự cố

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `incident_id` | Mã chuẩn bất biến | `INC-20260416-0042` |
| `title` | Tóm tắt triệu chứng/ảnh hưởng đã biết | “Tỷ lệ lỗi thanh toán tăng” |
| `declared_at` | Thời điểm kích hoạt chính thức, có múi giờ | `2026-04-16T09:12:00+07:00` |
| `detected_at` | Thời điểm phát hiện đầu tiên, có thể khác thời điểm tuyên bố | `2026-04-16T09:09:00+07:00` |
| `severity` | Mức độ hiện tại, có thể thay đổi | `SEV-2 (tạm thời)` |
| `state` | Trạng thái vòng đời vận hành | `INVESTIGATING` |
| `impact` | Ai bị ảnh hưởng, ở đâu, hiện tượng gì; tách dữ kiện và ước lượng | “Một phần giao dịch tại APAC lỗi 5xx” |
| `commander` / `owner` | Người chịu trách nhiệm điều phối | “On-call thanh toán (IC tạm)” |
| `coordination_url` | Nơi điều phối chuẩn | URL kênh/phòng ứng phó |
| `timeline_url` | Nhật ký có thứ tự thời gian | URL bản ghi sự cố |
| `next_update_at` | Mốc cập nhật tiếp theo | `2026-04-16T09:27:00+07:00` |

Có thể bổ sung danh sách dịch vụ, khu vực, mức ảnh hưởng định lượng và liên kết dashboard khi có bằng chứng. Không trì hoãn tuyên bố chỉ vì chưa điền hết trường tùy chọn. Các mốc thời gian trong hệ thống nên lưu dạng ISO 8601 kèm offset hoặc UTC; khi truyền thông cho đội ngũ Việt Nam có thể hiển thị `ICT (UTC+07:00)` và nêu rõ múi giờ.

## 5. Quy trình thực hành từ tín hiệu đến Incident Command

```mermaid
flowchart TD
    A["Phát hiện tín hiệu hoặc báo cáo người dùng"] --> B["Xác minh ảnh hưởng và kiểm tra sự cố đang mở"]
    B --> C{"Đã có sự cố chuẩn bao phủ hiện tượng này?"}
    C -- "Có" --> D["Gắn chứng cứ vào incident hiện có, báo IC"]
    C -- "Không" --> E{"Đạt điều kiện kích hoạt / rủi ro đáng kể?"}
    E -- "Chưa" --> F["Theo dõi theo runbook và đặt mốc đánh giá lại"]
    E -- "Có" --> G["Tuyên bố, chọn severity tạm và cấp mã"]
    G --> H["Chỉ định IC, mở kênh và bản ghi timeline"]
    H --> I["Thông báo nội bộ: ảnh hưởng, hành động, lần cập nhật kế tiếp"]
    I --> J["Điều tra, giảm thiểu, cập nhật và đánh giá lại severity"]
    F --> B
```

Một trình tự khả dụng trong phút đầu, với **mốc thời gian minh họa**, không thay thế SLA nội bộ:

1. **Phát hiện và kiểm chứng nhanh:** nhìn tín hiệu độc lập khi có thể (error rate, synthetic check, báo cáo khách hàng), xác định dịch vụ, vùng và thời điểm bắt đầu được biết.
2. **Kiểm tra trùng:** tra cứu incident đang mở; nếu đã có, tham gia cùng ID thay vì mở thêm một luồng điều phối.
3. **Tuyên bố:** ghi rõ “Đã tuyên bố”, giờ tuyên bố, severity ban đầu và lý do dựa trên ảnh hưởng hoặc nguy cơ.
4. **Tạo đầu mối:** cấp mã chuẩn, chỉ định IC hoặc IC tạm, mở kênh và timeline, thông báo cho nhóm cần tham gia.
5. **Ra mục tiêu và mốc kế tiếp:** IC chốt ưu tiên bảo vệ người dùng, kiểm tra lựa chọn giảm thiểu và ấn định thời điểm cập nhật tiếp theo. Nếu liên quan khách hàng, Communications Lead chuẩn bị thông điệp theo quy định.

Không biến bước này thành “họp tìm nguyên nhân gốc” trước khi huy động. Ưu tiên ban đầu là **nhận diện ảnh hưởng, bảo vệ người dùng, giảm thiểu và duy trì một bức tranh chung**.

### 5.1. Mẫu tuyên bố trong kênh nội bộ

```text
[DECLARE] INC-20260416-0042 | SEV-2 (tạm thời)
Thời điểm tuyên bố: 2026-04-16 09:12 ICT (UTC+07:00)
Dịch vụ: Payments API | Trạng thái: INVESTIGATING
Quan sát: Tỷ lệ 5xx tăng so với nền từ khoảng 09:09 ICT.
Ảnh hưởng đã biết: Một phần giao dịch APAC không hoàn tất.
Chưa xác minh: Nguyên nhân gốc; tỷ lệ khách hàng bị ảnh hưởng chính xác.
IC: on-call Payments (tạm), chờ bàn giao.
Kênh điều phối: <liên kết nội bộ>
Timeline/bản ghi chuẩn: <liên kết incident INC-20260416-0042>
Hành động trước mắt: Khoanh vùng theo region/version; đánh giá rollback.
Cập nhật tiếp theo: trước 09:27 ICT.
```

Bản tuyên bố nên phân biệt **quan sát đã xác minh**, **ước lượng**, **giả thuyết** và **điều chưa biết**. Không viết “do bản deploy mới gây ra” nếu tương quan thời gian chưa được kiểm tra. Nếu dùng dữ liệu cá nhân hoặc dữ liệu an ninh để điều tra, chỉ đưa vào nơi được cấp quyền phù hợp.

### 5.2. Thông báo, kênh và nguồn sự thật

- **Registry/bản ghi incident** giữ ID, severity, state, người phụ trách và liên kết; đây là điểm tra cứu chuẩn.
- **Kênh điều phối** dùng để ra quyết định, nêu chủ sở hữu hành động và xác nhận tiến độ.
- **Timeline** ghi sự kiện và bằng chứng theo thời gian; nên phân biệt “sự kiện xảy ra lúc” với “được ghi nhận lúc”.
- **Status page hoặc thông báo khách hàng** có thể có ID hiển thị riêng nhưng phải liên kết tới incident chuẩn trong hệ thống nội bộ; việc công bố tuân theo quyền hạn Communications Lead.
- **Ticket kỹ thuật** có thể được tạo sau; ticket number không thay thế incident ID.

Quy tắc hữu ích: trong mọi cập nhật chính thức, bắt đầu bằng **cùng mã incident**. Trong mọi quyết định quan trọng, ghi **ai quyết định, dựa trên bằng chứng nào, lúc nào và hành động tiếp theo là gì**.

## 6. Tình huống xuyên suốt: lỗi thanh toán sau một thay đổi

Giả sử một hệ thống thương mại điện tử có Payments API, hàng đợi xử lý giao dịch và dashboard giám sát. Trong tình huống này, các con số chỉ phục vụ học tập.

| Thời gian (ICT) | Quan sát hoặc hành động | Tác dụng |
| --- | --- | --- |
| **09:09** | Dashboard ghi tỷ lệ 5xx của Payments API tăng từ khoảng 0,3% lên 18%; synthetic checkout bắt đầu lỗi. | Có ít nhất hai nguồn bằng chứng, cần đánh giá khẩn. |
| **09:10** | On-call kiểm tra chưa có incident nào mở cho cùng triệu chứng; CS báo thêm giao dịch không thành công. | Củng cố thông tin ảnh hưởng, tránh trùng bản ghi. |
| **09:12** | On-call tuyên bố `SEV-2` tạm thời, registry cấp `INC-20260416-0042`. | Bắt đầu phản ứng phối hợp, ghi nhận `declared_at`. |
| **09:13** | Mở kênh điều phối, gắn dashboard, chỉ định IC tạm và Operations Lead. | Một đầu mối, phân tách chỉ huy và thao tác. |
| **09:16** | Giả thuyết: bản thay đổi gần nhất có thể liên quan; chưa kết luận. | Nhóm kiểm tra thay đổi và phương án giảm thiểu song song. |
| **09:20** | IC phê chuẩn rollback có kiểm soát theo runbook; ghi người thực hiện và kết quả. | Hành động giảm thiểu truy vết được. |
| **09:26** | Error rate giảm; IC chuyển sang theo dõi thay vì tuyên bố đã khôi phục ngay. | Cần xác nhận chức năng, backlog và tác động còn lại. |
| **09:40** | Chỉ số ổn định và thử nghiệm checkout đạt; IC ghi xác nhận khôi phục, cập nhật trạng thái. | Giữ cùng incident ID cho đến khi khép vòng đời. |

Ở 09:12, nguyên nhân chưa rõ nhưng đã đủ cơ sở tuyên bố vì chức năng thiết yếu suy giảm rõ rệt. Đến 09:20, giả thuyết có thể đúng hoặc sai; **định danh không đổi theo giả thuyết**. Khi giảm mức severity, chuyển trạng thái hay viết postmortem, vẫn dùng `INC-20260416-0042`.

Ví dụ timeline rút gọn:

```yaml
incident_id: INC-20260416-0042
title: "Tăng lỗi 5xx trên Payments API"
declared_at: "2026-04-16T09:12:00+07:00"
detected_at: "2026-04-16T09:09:00+07:00"
severity: SEV-2
state: MONITORING
impact: "Một phần giao dịch thanh toán tại APAC thất bại"
timeline:
  - at: "2026-04-16T09:12:00+07:00"
    event: "Declared"
    by: "payments-oncall"
  - at: "2026-04-16T09:20:00+07:00"
    event: "Bắt đầu rollback theo quyết định của IC"
    by: "operations-lead"
  - at: "2026-04-16T09:26:00+07:00"
    event: "Chỉ số lỗi giảm; chuyển sang theo dõi"
    by: "incident-commander"
```

Đoạn YAML này là **ví dụ về bản ghi vận hành**, không phải cấu trúc metadata của bài học và không yêu cầu triển khai đúng tên trường ở mọi hệ thống.

## 7. Các tình huống dễ gây nhầm lẫn

### Hai nhóm tuyên bố cùng lúc

Giả sử Payments và API Gateway cùng ghi nhận một làn sóng lỗi và tạo ra hai ID. IC cần kiểm tra **cửa sổ thời gian, bằng chứng liên hệ, phạm vi và nhiệm vụ khôi phục**. Nếu thực sự là cùng một sự cố, chọn một ID chuẩn và đánh dấu bản ghi kia là trùng/đã gộp. Truy vết lịch sử, các link cũ và người đã nhận thông báo vẫn phải hoạt động. Nếu hai lỗi độc lập cần kế hoạch khôi phục khác nhau, giữ hai ID và thêm quan hệ `related_incidents`.

### Một sự cố liên quan nhiều dịch vụ

Không tự động cấp thêm ID chỉ vì nhiều service phát cảnh báo. Nếu có một chiến lược điều phối và khôi phục chung, một incident với danh sách dịch vụ bị ảnh hưởng có thể phù hợp. Nếu có các sự kiện độc lập với quyền chỉ huy, timeline hoặc chu kỳ khôi phục riêng, tạo incident riêng và liên kết quan hệ cha–con hoặc liên quan theo quy định.

### Severity thay đổi

Khi phát hiện ảnh hưởng rộng hơn, cập nhật `SEV-2 → SEV-1` trong cùng bản ghi, ghi thời điểm, căn cứ và người quyết định; thông báo lại cho các bên theo chính sách. Hạ severity cũng cần bằng chứng. **Không tạo ID mới chỉ vì đổi severity.**

### Tuyên bố nhầm hoặc phát hiện trễ

Nếu đã tuyên bố nhưng điều tra cho thấy không có ảnh hưởng, đóng với kết luận phù hợp (ví dụ `false alarm`), lưu lý do và cải tiến ngưỡng cảnh báo. Nếu phát hiện sự cố sau khi bắt đầu một thời gian, giữ `detected_at`, `started_at` (nếu ước lượng được) và `declared_at` riêng; không sửa lùi giờ tuyên bố để tạo cảm giác ứng phó nhanh hơn.

### Lặp lại sau khôi phục

Nếu cùng triệu chứng quay lại ngay trong giai đoạn theo dõi và việc khôi phục trước đó chưa được xác nhận vững chắc, IC cân nhắc tiếp tục hoặc mở lại incident hiện có theo chính sách. Nếu đã khôi phục, kết thúc và sau một khoảng độc lập xuất hiện sự kiện mới, thường tạo ID mới và liên kết `recurrence_of`. Quyết định phải dựa trên vòng đời và bằng chứng, không chỉ tên service.

### Không truy cập được công cụ điều phối

Ưu tiên liên lạc khẩn cấp trên kênh dự phòng đã quy định và ghi timeline tạm có người chịu trách nhiệm. Khi registry trở lại, hòa giải mã và nhập lại mốc sự kiện với thời gian gốc. Không để mất nhật ký, không tự ý công bố dữ liệu nhạy cảm trên kênh dự phòng không được bảo vệ.

## 8. Tiêu chí chất lượng và sai lầm cần tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chờ có root cause rồi mới tuyên bố | Chậm huy động và tăng thời gian ảnh hưởng | Tuyên bố dựa trên ảnh hưởng/nguy cơ; đánh dấu nguyên nhân chưa rõ. |
| Mỗi nhóm tự đặt một mã trong chat | Phân mảnh timeline, trùng công việc, báo cáo sai | Dùng registry và một canonical ID; gắn alias nếu gộp. |
| Đặt tên incident theo thủ phạm chưa chứng minh | Gây thiên lệch điều tra và thông tin sai | Dùng tên mô tả triệu chứng hoặc ảnh hưởng. |
| Không ghi múi giờ hoặc mốc cập nhật | Khó tái dựng sự kiện và đối chiếu giữa đội ngũ | Dùng timestamp ISO 8601 có offset; nêu lần cập nhật kế tiếp. |
| Có ID nhưng không có IC | Nhiều hành động thiếu ưu tiên, quyền quyết định mơ hồ | Chỉ định IC tạm rồi bàn giao có ghi nhận. |
| Đổi ID khi severity đổi hoặc khi rollback | Mất liên kết postmortem và thống kê | Giữ ID bất biến; chỉ cập nhật thuộc tính/trạng thái. |
| Phát thông báo ra ngoài khi chưa có quyền | Thông tin chưa kiểm chứng hoặc rò rỉ chi tiết | Thực hiện qua Communications Lead và chính sách công bố. |

Có thể theo dõi chất lượng quy trình qua: **thời gian từ phát hiện đến tuyên bố**, tỷ lệ incident có ID và IC rõ ràng, số bản ghi trùng cần hòa giải, tỷ lệ cập nhật đúng nhịp, và mức độ đầy đủ của timeline. Đo để cải tiến hệ thống và runbook; không dùng một chỉ số đơn lẻ để quy trách nhiệm cá nhân. Một chỉ số giảm bất thường cũng cần kiểm tra xem đội ngũ có ngại tuyên bố hay không.

## 9. Checklist sử dụng ngay khi trực

Trước khi chuyển từ phát hiện sang xử lý kỹ thuật sâu, người điều phối xác nhận:

- [ ] Có tín hiệu/báo cáo và mô tả ảnh hưởng hoặc nguy cơ dựa trên bằng chứng.
- [ ] Đã kiểm tra sự cố đang mở để tránh tạo thêm incident trùng.
- [ ] Đã quyết định tuyên bố hoặc ghi lý do tiếp tục theo dõi cùng mốc đánh giá lại.
- [ ] Nếu tuyên bố: có **ID chuẩn**, giờ tuyên bố kèm múi giờ và severity tạm thời.
- [ ] Có **IC hoặc IC tạm**, kênh điều phối và nguồn ghi timeline chính.
- [ ] Thông báo đầu tiên phân biệt điều đã biết, điều chưa rõ và hành động trước mắt.
- [ ] Có người phụ trách liên lạc, mốc cập nhật kế tiếp và quy tắc nâng cấp severity.
- [ ] Ticket, dashboard, status page và tài liệu khác liên kết về cùng incident ID.
- [ ] Quyết định và thay đổi trạng thái tiếp theo được ghi có thời điểm/người thực hiện.

## 10. Thực hành và tự đánh giá

**Bài tập A — Quyết định tuyên bố.** Trong 4 phút, tỷ lệ lỗi checkout tăng mạnh ở một vùng, synthetic check thất bại và hỗ trợ khách hàng báo nhiều giao dịch không hoàn tất. Chưa có dữ liệu khẳng định nguyên nhân. Bạn làm gì đầu tiên?

*Gợi ý đáp án:* Kiểm tra incident đang mở, xác minh nhanh ảnh hưởng, tuyên bố theo chính sách nếu ngưỡng/rủi ro phù hợp; cấp ID chuẩn, đặt severity tạm thời, chỉ định IC và phát thông báo đầu tiên. Có thể điều tra nguyên nhân song song; không chờ xác nhận root cause.

**Bài tập B — Chọn mã chuẩn.** Nhóm Database mở `INC-20260416-0042`; nhóm Payments mở `INC-20260416-0043` cho các triệu chứng có cùng thời điểm. Có nên gộp ngay chỉ vì trùng thời gian?

*Gợi ý đáp án:* Không. So sánh dữ kiện nguyên nhân/phụ thuộc, phạm vi ảnh hưởng, quá trình khôi phục và đầu mối điều phối. Nếu là cùng một sự cố, hợp nhất theo quy trình và bảo toàn alias. Nếu là hai sự cố độc lập, giữ hai mã và liên kết.

**Bài tập C — Soạn thông báo đầu tiên.** Viết thông báo 6–8 dòng có ID, thời điểm tuyên bố, severity tạm, ảnh hưởng đã biết, điểm chưa rõ, IC, kênh phối hợp và lần cập nhật tiếp theo. Nhờ đồng đội kiểm tra xem người đến sau có thể hiểu hiện trạng và biết nơi tham gia hay không.

### Câu hỏi ôn tập

1. Vì sao một incident có thể được tuyên bố trước khi có root cause?
2. Khi tăng từ `SEV-2` lên `SEV-1`, yếu tố nào thay đổi và yếu tố nào phải giữ nguyên?
3. Timestamp, ticket ID và tên channel có đủ làm định danh canonical không? Vì sao?
4. Làm gì khi hai đội cùng cấp ID hoặc registry đang không khả dụng?
5. Tại sao thời điểm **phát hiện**, **bắt đầu ảnh hưởng**, **tuyên bố** và **khôi phục** nên được ghi riêng?

**Kết quả mong đợi:** Người học có thể từ một tín hiệu chưa hoàn chỉnh tạo ra **một bản tuyên bố có căn cứ, một định danh thống nhất và một điểm điều phối rõ ràng**; từ đó nhóm triển khai điều tra, giảm thiểu, thông báo và xác nhận khôi phục có thể truy vết đầy đủ.
