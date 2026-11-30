# Kế hoạch khắc phục sau audit quyền riêng tư

Một cuộc audit chỉ tạo ra giá trị bền vững khi các phát hiện được chuyển thành **biện pháp khắc phục có thể kiểm chứng**, chứ không dừng ở báo cáo và lời hứa “sẽ cải thiện”. Ví dụ, nếu audit phát hiện SDK analytics vẫn gửi định danh khi người dùng chưa đồng ý, việc sửa giao diện banner mà không tắt luồng gửi thực tế chưa xử lý được sai lệch. Nếu audit phát hiện token bị ghi vào log, chỉ xóa một dòng log không ngăn lỗi tái diễn ở API gateway, tracing hoặc SDK khác.

Trong chương **Đánh giá và audit** của mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, bài **Kế hoạch khắc phục sau audit** hướng dẫn lập và vận hành một kế hoạch có thể truy xuất từ *phát hiện → nguyên nhân → hành động → bằng chứng → xác minh hiệu lực → quyết định đóng*. Mục tiêu gắn trực tiếp với **Privacy by Design**, tối thiểu hóa thu thập dữ liệu, minh bạch, kiểm soát chia sẻ, lưu giữ và xóa, quyền của chủ thể dữ liệu cùng việc đánh giá tác động quyền riêng tư.

> **Giới hạn:** Bài học trình bày phương pháp quản trị và kiểm chứng kỹ thuật, không ấn định thời hạn khắc phục hay căn cứ pháp lý chung cho mọi tổ chức. Nghĩa vụ xử lý sự cố, thông báo, thời hạn lưu giữ, DPIA/PIA và phê duyệt rủi ro phải đối chiếu pháp luật áp dụng, cam kết hợp đồng và chính sách tổ chức.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Biến phát hiện audit thành bản ghi có **phạm vi, mức nghiêm trọng, chủ sở hữu, nguyên nhân, hành động và tiêu chí hoàn thành** rõ ràng.
2. Phân biệt **containment** (ngăn tác hại tiếp diễn), **correction** (sửa sai lệch hiện tại), **corrective action** (loại nguyên nhân gốc) và **preventive action** (ngăn sai lệch tương tự).
3. Ưu tiên xử lý theo tác động tới chủ thể dữ liệu, mức phơi lộ, khả năng tái diễn, nghĩa vụ và tính khẩn cấp; tránh chỉ chạy theo số lượng phát hiện.
4. Phân chia trách nhiệm giữa product, engineering, operations, security, privacy, legal/compliance, data owner và người xác minh độc lập.
5. Thiết kế phép thử và bằng chứng để chứng minh **biện pháp đã được triển khai và hoạt động**, không chỉ có ticket hoặc commit.
6. Quản lý rủi ro còn lại, ngoại lệ, phụ thuộc, thay đổi phạm vi, kiểm tra lại và báo cáo tiến độ sau audit.

## 2. Từ phát hiện audit đến kế hoạch hành động

**Phát hiện audit** (*audit finding*) là sự khác biệt đã được mô tả và có căn cứ giữa thực trạng và yêu cầu/tiêu chí đánh giá, hoặc một vấn đề cần chú ý được ghi theo quy tắc chương trình audit. Nó có thể là không phù hợp bắt buộc, điểm yếu kiểm soát, thiếu bằng chứng hoặc cơ hội cải tiến; không nên gộp các loại này thành một mức nghiêm trọng.

Ví dụ:

- **Tiêu chí:** Dữ liệu analytics thuộc diện cần đồng ý chỉ được thu thập khi điều kiện tương ứng đã được đáp ứng.
- **Thực trạng:** Trong thử nghiệm từ chối theo dõi, ứng dụng vẫn gửi `visitor_id` tới SDK bên thứ ba.
- **Bằng chứng:** Bản ghi network test giả lập, cấu hình SDK, phiên bản ứng dụng và thời điểm kiểm tra.
- **Khoảng cách:** Chặn cookie trên UI chưa chặn luồng SDK.
- **Hệ quả có thể có:** Thu thập/chia sẻ dữ liệu ngoài lựa chọn của chủ thể và sai lệch thông báo.
- **Hành động mong đợi:** Chặn hoạt động thu thập ở nơi phát sinh, xử lý dữ liệu đã nhận theo yêu cầu áp dụng, kiểm thử lại và thêm chốt ngăn tái diễn.

### 2.1. Bốn loại hành động dễ nhầm

| Khái niệm | Mục tiêu | Ví dụ khi token bị ghi vào log |
|---|---|---|
| **Containment — cô lập/giới hạn ngay** | Giảm phơi lộ hoặc tác hại đang diễn ra. | Tắt chế độ debug, giới hạn quyền xem kho log và ngăn tiếp tục gửi header nhạy cảm. |
| **Correction — sửa hiện trạng** | Xử lý sai lệch đã được phát hiện. | Cấu hình logger không ghi `Authorization`; đánh giá và xử lý bản ghi đã chứa token. |
| **Corrective action — khắc phục nguyên nhân gốc** | Loại bỏ điều kiện khiến lỗi xảy ra/tái diễn. | Xây event schema theo allowlist, chặn log raw headers trên mọi service, thêm test CI. |
| **Preventive action — phòng ngừa ở nơi khác** | Ngăn sai lệch tương tự trên các phạm vi có nguy cơ. | Rà soát gateway, APM, SDK và các module khác; cập nhật tiêu chuẩn logging và đào tạo. |

Có trường hợp một hành động phục vụ nhiều mục tiêu, nhưng trong kế hoạch nên chỉ ra rõ **nó giải quyết cái gì và bằng chứng nào xác minh**. “Đã vá lỗi” không tương đương “đã xử lý tác động quá khứ” hay “đã phòng ngừa tái diễn”.

### 2.2. Kết quả mong đợi của một kế hoạch tốt

Một kế hoạch sau audit cần cho người đọc trả lời được:

- **Phát hiện nào** đang được xử lý và tiêu chí nào bị ảnh hưởng?
- **Ai chịu trách nhiệm** quyết định, triển khai và kiểm tra lại?
- **Dữ liệu, hệ thống, nhóm chủ thể và đối tác nào** nằm trong phạm vi?
- **Làm gì ngay** để giảm nguy cơ, **làm gì lâu dài** để loại nguyên nhân?
- **Khi nào** hoàn thành từng mốc, theo cơ sở ưu tiên nào?
- **Bằng chứng nào** thể hiện hiệu lực chứ không chỉ việc hoàn tất công việc?
- **Rủi ro còn lại và ngoại lệ** được báo cáo, phê duyệt hoặc chuyển cấp ra sao?
- **Khi nào đóng phát hiện**, khi nào phải mở lại hoặc audit tiếp?

## 3. Đầu vào cần thu thập trước khi lập kế hoạch

Không nên khắc phục chỉ dựa trên một dòng mô tả như “cần tăng cường privacy”. Cần đối chiếu hồ sơ audit với thực tế của hệ thống, nhưng **không sao chép dữ liệu cá nhân thật vào ticket**.

| Đầu vào | Nội dung cần xác minh | Người thường tham gia |
|---|---|---|
| Báo cáo audit và tiêu chí | Mã phát hiện, phát biểu chuẩn, thực trạng, bằng chứng, mức đánh giá ban đầu. | Audit owner, privacy/compliance. |
| Danh mục dữ liệu | Loại dữ liệu cá nhân, độ nhạy, trường, chủ thể, mục đích và quyền liên quan. | Data owner, product, privacy. |
| Sơ đồ xử lý/DPIA/PIA | Luồng thu thập, chia sẻ, nhà cung cấp, hệ thống lưu và nghĩa vụ. | Architect, privacy, security. |
| Triển khai thực tế | API, SDK, IAM, DB, logs, cache, queue, backup, cấu hình sản xuất. | Engineering, platform, operations. |
| Ràng buộc pháp lý/hợp đồng | Nghĩa vụ, cam kết với chủ thể và bên nhận, hạn xử lý áp dụng. | Legal/privacy, vendor owner. |
| Bằng chứng và lịch sử | Kết quả thử nghiệm, sự cố tương tự, ngoại lệ còn hiệu lực, thay đổi gần đây. | Security, operations, audit. |
| Phụ thuộc | Nhóm tích hợp, thay đổi kiến trúc, bên thứ ba, kế hoạch release. | Project owner, engineering leads. |

**Phải phân biệt bằng chứng thực tế và giả định.** Khi nhà cung cấp chưa xác nhận thời hạn lưu, ghi “chưa xác minh” với owner và bước cần làm; không tự đổi thành “đã xóa” hoặc “an toàn”. Nếu phát hiện nêu sai phạm vi, thống nhất làm rõ với nhóm audit và lưu lịch sử điều chỉnh, thay vì âm thầm sửa mô tả để giảm mức độ.

### 3.1. Bảo vệ chính hồ sơ audit

Báo cáo audit có thể chứa sơ đồ kiến trúc, thông tin về lỗ hổng, ID người dùng hoặc bản chụp màn hình. Từ đầu quy trình:

1. Lưu bằng chứng ở kho có phân quyền, mã hóa và audit truy cập phù hợp.
2. Dùng **tham chiếu bằng chứng**, không dán nguyên giá trị nhạy cảm vào ticket/chat.
3. Giới hạn danh sách người nhận khi phân công và báo cáo.
4. Che thông tin chủ thể trong bản báo cáo cho ban quản lý nếu không cần nhận dạng.
5. Xác định hạn lưu của báo cáo, bản xuất, log kiểm thử và hồ sơ xác minh theo quy định áp dụng.

## 4. Phân loại và ưu tiên dựa trên rủi ro

Không phải finding nào cũng có cùng tính khẩn cấp. Một cookie analytics ghi nhận ngoài lựa chọn người dùng, quyền xem dữ liệu trẻ em quá rộng hoặc token thật trong logs có thể cần hành động tức thì; một thiếu sót định dạng tài liệu cũng cần sửa nhưng thường không cùng mức ưu tiên.

### 4.1. Các yếu tố quyết định

| Yếu tố | Câu hỏi | Tác động đến ưu tiên |
|---|---|---|
| **Mức độ nhạy cảm** | Có hồ sơ trẻ em, sức khỏe, tài chính, dữ liệu định vị, bí mật xác thực? | Tăng hậu quả tiềm ẩn khi lộ/ sử dụng sai. |
| **Quy mô và số người bị ảnh hưởng** | Bao nhiêu chủ thể/bản ghi, thời gian phơi lộ? | Hỗ trợ lượng hóa phạm vi, không tự phủ nhận tác hại của nhóm nhỏ. |
| **Khả năng tiếp cận và khai thác** | Dữ liệu mở công khai, trong hệ thống nhiều người đọc, hay bị chặn nhiều lớp? | Tác động mức phơi lộ và khả năng sự cố xảy ra. |
| **Thời gian tồn tại** | Vấn đề đang hoạt động hay đã ngừng? Có lưu ở backup/đối tác? | Ảnh hưởng nhu cầu containment và kiểm tra quá khứ. |
| **Khả năng tái diễn/lan rộng** | Một endpoint hay nhiều service dùng chung cấu hình? | Xác định phạm vi khắc phục nguyên nhân gốc. |
| **Điều kiện bắt buộc** | Có yêu cầu pháp lý, hợp đồng, quyết định phê duyệt hoặc hạn chót cụ thể? | Có thể khiến hành động phải thực hiện sớm bất kể điểm risk. |
| **Khả năng phát hiện/khôi phục** | Có log, cảnh báo, thu hồi token, cơ chế xóa, bằng chứng truy vết không? | Ảnh hưởng mức bất định và hậu quả còn lại. |

Không dùng **điểm số đơn thuần** để phủ nhận nghĩa vụ pháp lý hoặc nguy cơ nghiêm trọng. Mức ưu tiên phải kết hợp đánh giá định tính, bằng chứng và quy tắc chuyển cấp của tổ chức.

### 4.2. Ma trận minh họa

Ma trận dưới đây là **khung nội bộ minh họa**, không phải chuẩn bắt buộc hoặc thời hạn pháp lý.

| Khả năng \\ Tác động | Thấp | Trung bình | Cao |
|---|---|---|---|
| **Thấp** | Thấp | Trung bình | Cao |
| **Trung bình** | Trung bình | Cao | Rất cao |
| **Cao** | Cao | Rất cao | Rất cao |

Trong đó:

- **Tác động** đánh giá ảnh hưởng tới quyền, an toàn, danh tiếng, cơ hội hoặc quyền kiểm soát dữ liệu của chủ thể, không chỉ chi phí của doanh nghiệp.
- **Khả năng** dựa trên mức phơi lộ, điều kiện truy cập, trạng thái kiểm soát và bằng chứng đã kiểm.
- **Độ bất định** phải được ghi riêng; thiếu dữ liệu không đồng nghĩa khả năng thấp.
- **Tính cấp bách** có thể được nâng bởi sự cố đang xảy ra, hạn xử lý bắt buộc hoặc khả năng mất bằng chứng.

Ví dụ, một vấn đề có điểm “Trung bình” nhưng liên quan dữ liệu trẻ em đang bị gửi cho bên thứ ba ngoài mục đích có thể cần containment ngay và xem xét nghĩa vụ xử lý sự cố.

### 4.3. Quy định thời hạn thế nào?

Thời hạn trong kế hoạch cần được **tổ chức phê duyệt** dựa trên: mức nguy cơ, nghĩa vụ áp dụng, khả năng triển khai, kế hoạch release và thời gian đủ để **kiểm chứng hiệu lực**. Nên tách:

- **Hạn containment:** khi nào chặn tác hại đang diễn ra.
- **Hạn triển khai correction:** khi nào thay đổi kỹ thuật/quy trình được đưa vào môi trường cần bảo vệ.
- **Hạn corrective/preventive action:** khi nào loại nguyên nhân và phổ biến biện pháp liên quan.
- **Hạn effectiveness verification:** khi nào kiểm thử đủ dữ liệu để kết luận biện pháp hoạt động.
- **Hạn review lại:** khi nào kiểm tra khả năng tái diễn.

Không ghi “đã hoàn thành” khi mới deploy nhưng chưa có test xác minh.

## 5. Điều tra nguyên nhân gốc thay vì xử lý triệu chứng

Nếu tìm sai nguyên nhân, hệ thống có thể lặp lại đúng phát hiện sau vài tuần. Một phương pháp quen thuộc là **5 Whys** (hỏi “vì sao” liên tiếp), kết hợp phân tích luồng dữ liệu, thay đổi cấu hình, sự kiện và trách nhiệm.

### 5.1. Ví dụ: log chứa số điện thoại

1. **Vì sao** số điện thoại xuất hiện trong log? — Middleware ghi nguyên JSON request khi validation thất bại.
2. **Vì sao** middleware ghi nguyên request? — Cấu hình debug được tái sử dụng trong production.
3. **Vì sao** cấu hình debug đi vào production? — Không có phân tách cấu hình và kiểm tra biến môi trường trong release pipeline.
4. **Vì sao** không bị phát hiện? — Bộ test chỉ kiểm tra application logger, không kiểm tra middleware và collector.
5. **Vì sao** phạm vi test không bao phủ? — Chưa có **danh mục telemetry sink** và owner của kiểm soát logging theo toàn tuyến.

**Nguyên nhân gốc có thể là tổng hợp nhiều yếu tố**, không chỉ một dòng code. Để xác minh, cần đối chiếu commit, cấu hình, bằng chứng test và dữ liệu luồng xử lý thực tế.

### 5.2. Cấu trúc phân tích nguyên nhân

| Nhóm | Câu hỏi | Ví dụ hành động |
|---|---|---|
| **Thiết kế** | Contract dữ liệu có hạn chế field/mục đích không? | Tách DTO/allowlist theo endpoint. |
| **Kỹ thuật** | Mặc định SDK, logger hoặc IAM có quá rộng? | Tắt auto-capture, giảm scope, đặt policy deny. |
| **Quy trình** | Review có kiểm tra privacy trước release không? | Thêm checklist và privacy test gate. |
| **Con người/đào tạo** | Người triển khai có biết rủi ro từ log và tracing? | Training bằng ví dụ giả lập, tài liệu thực hành. |
| **Quản trị** | Ai sở hữu retention/consent/vendor? Có quyền quyết định? | Chỉ định data owner, trách nhiệm phê duyệt và giám sát. |
| **Đo lường** | Có cơ chế phát hiện hồi quy và xử lý cảnh báo? | Canary test, cảnh báo cấu hình lệch. |

Không nên dừng ở “lập trình viên chưa cẩn thận” nếu quy trình, thư viện hoặc quyền mặc định khuyến khích cùng loại lỗi. Nhưng cũng không quy lỗi “thiếu quy trình” nếu vấn đề là việc không thực thi kiểm soát đã được xác định.

## 6. Vòng đời một finding: từ mở đến đóng có kiểm chứng

```mermaid
flowchart TD
    A["Audit finding có bằng chứng"] --> B["Xác minh phạm vi, tiêu chí, mức độ"]
    B --> C{"Có rủi ro đang diễn ra?"}
    C -- "Có" --> D["Containment / xử lý sự cố khi cần"]
    C -- "Không" --> E["Phân tích nguyên nhân gốc"]
    D --> E
    E --> F["Kế hoạch CAPA: owner, actions, deadlines, evidence"]
    F --> G["Phê duyệt và ưu tiên"]
    G --> H["Thực thi, kiểm soát thay đổi"]
    H --> I["Kiểm thử hiệu lực độc lập"]
    I --> J{"Đạt tiêu chí đóng?"}
    J -- "Chưa đạt" --> K["Ghi lỗi / điều chỉnh CAPA / tái kiểm thử"]
    K --> H
    J -- "Đạt" --> L["Đánh giá rủi ro còn lại và quyết định đóng"]
    L --> M["Theo dõi sau đóng và phòng ngừa tái diễn"]
```

### 6.1. Định nghĩa trạng thái

| Trạng thái | Ý nghĩa | Điều kiện chuyển |
|---|---|---|
| `OPEN` | Phát hiện đã được ghi nhận, chưa có kế hoạch được duyệt. | Owner xác minh phạm vi và mức độ. |
| `TRIAGED` | Đã xác định mức ưu tiên, containment và trách nhiệm. | Kế hoạch và root cause được đề xuất. |
| `PLAN_APPROVED` | Kế hoạch CAPA có owner, mốc và tiêu chí xác minh. | Bắt đầu triển khai. |
| `IN_PROGRESS` | Đang thực hiện biện pháp. | Có bằng chứng triển khai tương ứng. |
| `READY_FOR_VERIFICATION` | Nhóm xử lý đã cung cấp bằng chứng. | Người xác minh kiểm thử độc lập. |
| `VERIFICATION_FAILED` | Biện pháp chưa đạt điều kiện hoặc bằng chứng thiếu. | Trả về bước sửa, cập nhật mốc và rủi ro. |
| `CLOSED_VERIFIED` | Tiêu chí được kiểm tra và người có thẩm quyền chấp nhận kết quả. | Theo dõi hậu kiểm theo rủi ro. |
| `OPEN_RISK_DECISION` | Chưa khắc phục đầy đủ; đang chờ quyết định rủi ro/ngoại lệ hợp lệ. | Không được gắn nhãn đã khắc phục. |

Đây là workflow ví dụ. Tên trạng thái có thể khác ở từng hệ thống, nhưng **phải phân biệt hoàn thành việc triển khai với hoàn thành xác minh**. Không gộp `RISK_ACCEPTED` vào `CLOSED_VERIFIED` vì hai kết quả mang ý nghĩa khác nhau.

## 7. Action register: hồ sơ theo dõi khắc phục

Một **corrective action register** hoặc **CAPA tracker** giữ dấu vết từng phát hiện và từng hành động. Không nên chỉ có cột “Task – Owner – Done”.

### 7.1. Các trường cần quản lý

| Nhóm thông tin | Trường đề xuất | Lý do |
|---|---|---|
| **Nhận diện** | `finding_id`, audit cycle, version, tiêu chí, severity, nguồn phát hiện. | Truy xuất về bằng chứng audit ban đầu. |
| **Bối cảnh dữ liệu** | Mục đích, loại dữ liệu/chủ thể, hệ thống, bên nhận, vùng lưu. | Đo tác động quyền riêng tư và phạm vi sửa. |
| **Root cause** | Giả thuyết, kết quả điều tra, nguyên nhân đã xác minh, evidence ref. | Không chỉ vá biểu hiện. |
| **Containment** | Bước ngăn tiếp diễn, owner, mốc, trạng thái. | Bảo vệ chủ thể khi sửa dài hạn chưa xong. |
| **Hành động** | Mã action, loại correction/corrective/preventive, mô tả, dependency. | Quản lý công việc theo mục tiêu riêng. |
| **Trách nhiệm** | Accountable owner, action owner, reviewer/verifier. | Không mơ hồ “team backend chịu trách nhiệm”. |
| **Mốc** | Due date, milestone, check-in, tình trạng trễ, lý do đổi hạn. | Phát hiện sớm block và chuyển cấp. |
| **Bằng chứng** | PR/config version, test case, kết quả staging/prod, reference đã bảo vệ. | Người khác có thể kiểm chứng. |
| **Kết quả** | Verification method, actual result, residual risk, decision, closing reviewer/date. | Ngăn đóng bằng tuyên bố chủ quan. |
| **Theo dõi** | Re-test date, metric, trigger tái đánh giá. | Phát hiện hồi quy. |

**Một finding có thể có nhiều action**, và một action có thể hỗ trợ xử lý nhiều finding. Cần quan hệ tham chiếu rõ để không mất dấu từng tiêu chí được khắc phục.

### 7.2. Ví dụ bảng theo dõi rút gọn

Dữ liệu dưới đây hoàn toàn **giả lập**, mốc thời gian chỉ để minh họa cách lập kế hoạch.

| Finding | Rủi ro/chỗ thiếu | Action / owner | Hạn kế hoạch | Bằng chứng để đóng |
|---|---|---|---|---|
| `PRIV-001` | Analytics vẫn gửi ID trước lựa chọn hợp lệ. | Chặn SDK ở source; mobile lead. | 2026-12-05 | E2E test: từ chối và rút lại không phát event tới vendor. |
| `PRIV-002` | Proxy log chứa header nhạy cảm. | Redaction + test pipeline; platform lead. | 2026-12-03 | Canary test ở proxy, collector, SIEM và alert. |
| `PRIV-003` | Hồ sơ cũ quá hạn ở archive. | Retention job + inventory; data owner. | 2026-12-12 | Test TTL/xóa trên kho chính, archive và phạm vi backup. |
| `PRIV-004` | DSAR không bao phủ cache thiết bị. | Bổ sung data map và mobile cleanup; product owner. | 2026-12-15 | Test yêu cầu xóa với tài khoản giả, đối chiếu API + cache. |

Mốc trong bảng không phải SLA bắt buộc; tổ chức cần xác định hạn thật theo mức độ, nghĩa vụ và năng lực triển khai. Nếu `PRIV-002` có token thực bị lộ, cần kích hoạt xử lý sự cố và biện pháp tức thời thay vì chờ đến hạn mẫu.

## 8. RACI và trách nhiệm phê duyệt

Kế hoạch cần **một người chịu trách nhiệm cuối cùng** cho mỗi finding và người được giao cụ thể cho từng action, đồng thời tách người triển khai khỏi người xác minh theo mức độ rủi ro.

| Hoạt động | Product/Data owner | Engineering/Platform | Security | Privacy/Legal | Audit/Independent reviewer |
|---|---|---|---|---|---|
| Xác minh phạm vi và chủ thể bị ảnh hưởng | A/R | C | C | C | C |
| Ngăn rủi ro kỹ thuật tức thời | C | R | A/C | C | I |
| Đánh giá nghĩa vụ, quyền và tác động | C | C | C | A/R | I |
| Phân tích nguyên nhân gốc | C | R | A/C | C | C |
| Thực thi biện pháp kỹ thuật | A | R | C | C | I |
| Kiểm thử kiểm soát và quyền riêng tư | C | R | R/C | C | A/R cho xác minh độc lập |
| Phê duyệt rủi ro còn lại / ngoại lệ | A theo quyền hạn | C | C | C/A theo trách nhiệm | C |
| Quyết định đóng có bằng chứng | C | C | C | C | A/R theo quy trình |

**R** = trực tiếp thực hiện; **A** = chịu trách nhiệm/phê duyệt; **C** = được tham vấn; **I** = được thông báo. Bảng minh họa cơ cấu trách nhiệm, không áp đặt rằng kiểm toán nội bộ hoặc DPO luôn là người phê duyệt mọi quyết định. Cần cấu hình **một accountable owner được chỉ định rõ theo chính sách** cho từng đầu việc, tránh đọc ký hiệu A/C như nhiều người cùng chịu trách nhiệm cuối cùng.

### 8.1. Nguyên tắc độc lập khi xác minh

- Người viết bản sửa có thể tự chạy unit test, nhưng không nên **tự mình quyết định đóng** sai lệch rủi ro cao mà không có review phù hợp.
- Auditor có trách nhiệm kiểm tra bằng chứng khách quan; nếu audit team đã trực tiếp thiết kế/triển khai biện pháp, cần xem xét xung đột vai trò và cách xác minh thay thế.
- Privacy/legal xác định nghĩa vụ và tính phù hợp về xử lý dữ liệu; security xác nhận hiệu lực kỹ thuật; business owner xác nhận mục đích và khả năng vận hành.
- Khi một vendor phải sửa hệ thống của họ, cần bằng chứng từ vendor **và** kiểm tra tích hợp trong phạm vi tổ chức kiểm soát, không chỉ dựa vào thư xác nhận.

## 9. Thiết kế biện pháp theo lớp thay vì một bản vá đơn lẻ

Những phát hiện quyền riêng tư thường cần sửa **thiết kế, triển khai, quản trị và quan sát** cùng lúc.

| Loại finding | Correction/containment ban đầu | Corrective và preventive action |
|---|---|---|
| Thu thập quá nhiều trường trong API | Ngừng gửi/nhận trường không cần; hạn chế quyền. | DTO allowlist, contract test, review mục đích trước khi thêm field. |
| Banner consent không kiểm soát SDK | Chặn phát sự kiện, tắt integration không hợp lệ. | State machine đồng ý, regression test từ chối/rút lại, kiểm kê SDK. |
| Quá nhiều nhân viên xem dữ liệu trẻ em | Thu hồi quyền quá rộng, giám sát truy cập. | RBAC + quan hệ + cấp trường, access review, kiểm tra quyền theo đối tượng. |
| Token và PII trong log | Tắt raw logging, giới hạn log access, xem xét thu hồi token. | Structured logging allowlist, redaction ở source, collector test và schema gate. |
| Dữ liệu lưu quá hạn | Dừng tạo bản sao không cần và áp dụng deletion plan phù hợp. | Retention matrix theo kho, TTL, job cleanup và test backup/restore. |
| Nhà cung cấp dùng data ngoài mục đích | Hạn chế/tạm dừng chia sẻ khi cần và theo thẩm quyền. | Rà soát contract, mapping recipient/purpose, due diligence và vendor review. |
| Yêu cầu xóa chưa xử lý hết hệ thống | Xử lý thủ công có kiểm soát cho yêu cầu đang tồn. | Data map, orchestrated deletion, reconciliation và SLA theo luật/chính sách. |
| DPIA/PIA thiếu luồng data mới | Tạm kiểm soát mở rộng xử lý chưa được đánh giá khi phù hợp. | Change trigger, ownership, review kiến trúc và cập nhật DPIA/PIA. |

**Ưu tiên Privacy by Design:** Nếu một trường không cần thiết, biện pháp tốt nhất thường là **không thu thập hoặc không chia sẻ**, thay vì chỉ mã hóa bản sao dư thừa. Nếu phải xử lý dữ liệu, giới hạn mục đích, độ chi tiết, quyền truy cập, thời hạn và người nhận.

## 10. Kế hoạch thực thi theo hai nhịp

Để tránh rơi vào tình huống “đợi hệ thống mới hoàn chỉnh rồi mới giảm rủi ro”, có thể chia thành **kiểm soát tạm thời có kiểm chứng** và **sửa bền vững**.

### Nhịp A — Giảm nguy cơ tức thời

- Ngừng thu thập hoặc chia sẻ ngoài điều kiện hợp lệ.
- Thu hẹp quyền với dữ liệu nhạy cảm hoặc kho logs đang phơi lộ.
- Cô lập integration có nguy cơ, vô hiệu hóa debug và export không cần thiết.
- Thu hồi/đổi secret nếu phát hiện dữ liệu xác thực thực sự bị phơi lộ và việc thu hồi là phù hợp.
- Kiểm tra có phải **sự cố dữ liệu cá nhân** hay không, kích hoạt response và đánh giá nghĩa vụ thông báo khi cần.
- Lưu bằng chứng tối thiểu, bảo vệ dữ liệu phục vụ điều tra theo quy trình; không xóa tùy tiện làm mất chứng cứ phải giữ.

### Nhịp B — Loại nguyên nhân và chứng minh hiệu lực

- Thiết kế lại contract, schema, IAM hoặc consent flow.
- Thêm kiểm thử tự động và kiểm soát cấu hình trong CI/CD.
- Xử lý bản sao đã phát sinh, vendor và retention theo quy trình.
- Cập nhật dữ liệu trong RoPA, DPIA/PIA, thông báo riêng tư hoặc chính sách nếu thực tế thay đổi.
- Đào tạo người vận hành, cập nhật runbook và kiểm tra phân công.
- Thực hiện test tích hợp/đầu cuối, review độc lập và rà soát phát sinh sau sửa.

**Kiểm soát tạm thời cũng phải có TTL, owner và kế hoạch thay thế.** Một rule firewall tạm thời tồn tại vô hạn có thể che vấn đề mà không giải quyết nguyên nhân và tạo thêm rủi ro vận hành.

## 11. Hồ sơ YAML minh họa một kế hoạch CAPA

Mẫu sau chỉ dùng để học và tùy biến, **không phải một định dạng nộp cho cơ quan quản lý**. Các mốc và mã tài nguyên đều giả lập; không có dữ liệu cá nhân thật.

```yaml
privacy_audit_remediation:
  finding_id: "PRIV-002"
  audit_ref: "AUDIT-DEMO-2026-Q4"
  title: "Sensitive headers exposed to telemetry"
  severity: "HIGH"
  status: "IN_PROGRESS"
  criteria_ref: "internal-privacy-logging-policy-v3"
  affected_processing:
    purposes: ["authentication", "security_monitoring"]
    data_classes: ["session_token", "request_metadata"]
    affected_systems: ["api_gateway", "log_collector", "siem"]
    subjects: ["application_users"]
    environment: "production"
  evidence:
    initial_finding_ref: "restricted://audit/demo/PRIV-002"
    facts_verified: ["proxy may log header when debug is enabled"]
    unknowns: ["historical backup exposure"]
  root_cause:
    summary: "Gateway debug template bypassed log allowlist"
    status: "VERIFIED"
    evidence_ref: "restricted://capa/demo/root-cause-review"
  containment:
    description: "Disable raw header capture and restrict log access"
    owner: "platform-lead"
    status: "DONE"
    verification_ref: "restricted://tests/demo/containment"
  actions:
    - id: "A-01"
      category: "correction"
      description: "Deploy safe gateway logging configuration"
      owner: "platform-lead"
      due_at: "2026-12-03"
      status: "DONE"
      evidence_ref: "restricted://change/demo/gateway-config"
    - id: "A-02"
      category: "corrective"
      description: "Enforce allowlist event schema in CI and collector"
      owner: "security-engineering"
      due_at: "2026-12-08"
      status: "IN_PROGRESS"
      depends_on: ["A-01"]
    - id: "A-03"
      category: "preventive"
      description: "Scan similar services and train operators"
      owner: "security-owner"
      due_at: "2026-12-10"
      status: "PLANNED"
  verification:
    method: "synthetic_canary_end_to_end"
    required_sinks:
      - "api_gateway"
      - "collector"
      - "siem"
      - "alerts"
    positive_assertions:
      - "operational_event_remains_available"
    negative_assertions:
      - "no_test_token_or_private_header"
    verifier: "independent-reviewer"
    result: "PENDING"
  residual_risk:
    status: "TO_BE_ASSESSED"
    decision_owner: "designated-risk-owner"
  follow_up:
    recheck_trigger: "gateway_upgrade_or_telemetry_change"
    review_date: "2026-12-20"
```

**Lưu ý:** Đường `restricted://...` trong ví dụ chỉ là **tham chiếu minh họa**, không phải URL thật. Khi triển khai, liên kết bằng chứng phải trỏ tới hệ thống được phân quyền; không ghi giá trị token hoặc bản chụp chứa PII vào file theo dõi.

### 11.1. Các quy tắc toàn vẹn hồ sơ

- `finding_id` giữ ổn định giữa báo cáo audit, ticket, bằng chứng và quyết định đóng.
- Mỗi action có owner, mục đích, deadline và trạng thái; hành động có phụ thuộc cần mô tả rõ.
- Trạng thái triển khai `DONE` **không** tự chuyển `verification.result` thành `PASS`.
- Khi thay đổi mức nghiêm trọng, hạn hoặc phạm vi, ghi lịch sử ai thay đổi, lý do và phê duyệt phù hợp.
- Không dùng một trường `notes` tự do để chứa hồ sơ người dùng hoặc bí mật thu được trong audit.
- Nếu một sink hoặc nhà cung cấp chưa có kết quả xác minh, giữ `NOT_VERIFIED` hoặc `PENDING`.

## 12. Chứng minh biện pháp thực sự có hiệu lực

Một PR được merge hoặc chính sách được cập nhật chỉ là bằng chứng **có hành động**, chưa chứng minh **quyền riêng tư được bảo vệ** trong vận hành.

### 12.1. Ba lớp bằng chứng

| Lớp | Nội dung chứng minh | Ví dụ |
|---|---|---|
| **Thiết kế** | Cách xử lý phù hợp mục đích, nguyên tắc minimization và tiêu chí audit. | Contract schema, chính sách log, dataflow cập nhật. |
| **Triển khai** | Thay đổi hiện diện tại môi trường đích, cấu hình/version phù hợp. | Deployment record, config hash, migration, vendor confirmation. |
| **Hiệu lực** | Tình huống đã phát hiện không còn xảy ra và kiểm soát cần thiết vẫn vận hành. | E2E test, permission negative test, kiểm thử TTL/consent, audit trail. |

### 12.2. Tiêu chí nghiệm thu theo loại finding

| Finding | Test tích cực: vẫn làm đúng việc cần làm | Test tiêu cực: không còn sai lệch |
|---|---|---|
| Analytics ngoài lựa chọn | Tính năng cần thiết vẫn hoạt động; event được phép chỉ gửi khi đủ điều kiện. | Từ chối/rút lại không còn cookie hoặc tracking request thuộc mục đích bị từ chối. |
| Log chứa bí mật | Có event code và request ID cần cho bảo mật. | Canary token không xuất hiện ở app, gateway, collector, SIEM, alert, ticket test. |
| Quyền xem hồ sơ quá rộng | Người được phân công vẫn xem được đúng trường cần thiết. | Actor khác tenant, khác trẻ, quan hệ hết hạn hoặc role không phù hợp bị deny. |
| Retention quá hạn | Dữ liệu đang cần theo nghĩa vụ còn truy cập được bởi người có quyền. | Dữ liệu đã quá hạn không còn ở các kho thuộc phạm vi xử lý theo quy tắc được phê duyệt. |
| Yêu cầu xóa thiếu hệ thống | Yêu cầu hợp lệ được ghi nhận, trạng thái xử lý được theo dõi. | Không còn bản sao thuộc phạm vi phải xóa trong cache, queue, vendor khi đến hạn/điều kiện tương ứng. |
| Thông báo riêng tư không khớp thực tế | Nội dung thông báo mô tả đúng các luồng cần thiết. | Không còn SDK hoặc người nhận ngoài mục đích/thông tin đã công bố. |

**Kiểm thử không dùng dữ liệu thật** nếu không cần. Dùng tài khoản/ID giả, `example.test`, canary nhân tạo, hồ sơ trẻ giả lập và kết quả đã che trường nhạy cảm.

### 12.3. Ví dụ kiểm thử luồng consent với Gherkin

```gherkin
Feature: Analytics respects user choice

  Scenario: First visit without applicable consent
    Given a fresh test profile without analytics consent
    When the test user opens the application
    Then essential application features remain available
    And no analytics tracking event is sent to the analytics vendor

  Scenario: User declines analytics
    Given the user explicitly declines analytics
    When the user navigates and performs normal actions
    Then no analytics tracking identifier is created for that purpose
    And no analytics event is transmitted for that purpose

  Scenario: User withdraws consent
    Given the user previously allowed analytics
    When the user withdraws the permission
    Then new analytics collection for that purpose stops
    And controlled cookies or identifiers are handled per deletion policy
    And historical data is reviewed under the applicable requirements
```

Các bước trên phải được triển khai thành kiểm tra **network/storage và bên nhận**, không chỉ assert trạng thái checkbox. Nếu pháp luật áp dụng có điều kiện khác với cơ chế đồng ý minh họa, tiêu chí cần được điều chỉnh cho mục đích thực tế.

## 13. Biện pháp khắc phục đối với dữ liệu đã bị ảnh hưởng

Sửa logic để ngăn thu thập mới **không xử lý tự động** dữ liệu đã thu thập hoặc chia sẻ trước đó. Kế hoạch CAPA phải xem xét riêng:

1. **Phạm vi quá khứ:** các dữ liệu nào đã bị thu thập, ghi log, gửi đối tác hoặc giữ quá hạn? Có thể ước lượng/kiểm tra trong phạm vi nào?
2. **Rủi ro hiện tại:** dữ liệu có đang bị truy cập ngoài quyền, có bí mật cần thu hồi hoặc nguy cơ đối với người dễ bị tổn thương không?
3. **Nghĩa vụ sự cố và quyền chủ thể:** có phải kích hoạt incident response, đánh giá thông báo, xử lý yêu cầu xóa/truy cập/chỉnh sửa không?
4. **Bản sao phụ:** queue, backup, archive, crash report, analytics, CSV export, email hỗ trợ và vendor đã nhận?
5. **Giới hạn hợp lệ:** có nghĩa vụ giữ bằng chứng, ràng buộc lưu trữ hoặc khó khăn về khả năng xóa chọn lọc không?
6. **Bằng chứng xử lý:** xác nhận xóa/hạn chế từ bên nhận, kết quả test, hồ sơ ngoại lệ hoặc thời hạn tiếp tục được bảo vệ.

Việc xóa vật lý tuyệt đối trên mọi phương tiện lưu trữ không phải lúc nào cũng chứng minh được; quản trị cần nêu rõ phạm vi, cơ chế xóa/khóa, chu kỳ backup và những giới hạn thực tế. Không nên đưa ra cam kết “đã xóa hết ở mọi nơi” nếu còn thiếu bằng chứng về đối tác hoặc backup.

## 14. Rủi ro còn lại, ngoại lệ và chấp nhận rủi ro

Không phải finding nào cũng có thể xử lý hoàn toàn bằng một release. Có thể tồn tại phụ thuộc vendor, yêu cầu tương thích, hoặc dữ liệu phải giữ theo nghĩa vụ pháp lý. Điều quan trọng là **quản lý minh bạch rủi ro còn lại**.

### 14.1. Ba kết quả khác nhau

- **Khắc phục được xác minh:** tiêu chí đã đạt và có bằng chứng phù hợp; có thể xem xét đóng finding theo thẩm quyền.
- **Khắc phục một phần:** một số chặng đã đạt nhưng vẫn còn thiếu (ví dụ đã chặn collection mới, chưa xác minh retention ở vendor); **không được ghi “đã khắc phục hoàn toàn”**.
- **Rủi ro còn lại được quyết định theo quy trình:** nếu luật/chính sách cho phép, người có thẩm quyền có thể chọn giải pháp bù trừ, thay đổi phạm vi hoặc chấp nhận một phần rủi ro với điều kiện, thời hạn và giám sát.

### 14.2. Hồ sơ yêu cầu ngoại lệ nên ghi

| Trường | Nội dung |
|---|---|
| Finding và điều kiện không đạt | Mô tả đúng tiêu chí, phạm vi và hệ thống. |
| Lý do không thể khắc phục đúng kế hoạch | Phụ thuộc kỹ thuật, năng lực vendor, lịch migration hoặc vấn đề khác có bằng chứng. |
| Ảnh hưởng tới chủ thể dữ liệu | Loại dữ liệu, nhóm chủ thể, khả năng phơi lộ và hậu quả có thể xảy ra. |
| Nghĩa vụ bắt buộc | Điều gì phải thực hiện không thể được miễn bằng quyết định nội bộ? |
| Kiểm soát bù trừ | Giảm phạm vi, tắt tính năng, giới hạn quyền, monitoring hoặc giải pháp thay thế. |
| Rủi ro còn lại | Phương pháp đánh giá và bất định. |
| Thẩm quyền phê duyệt | Người/quy trình có quyền, ý kiến security/privacy/legal khi cần. |
| Thời hạn ngoại lệ | Mốc hết hiệu lực, hạn rà soát, trigger nếu thay đổi hoàn cảnh. |
| Kế hoạch dài hạn | Hành động, owner, lịch và tiêu chí cuối cùng. |

**Không dùng “risk acceptance” để hợp thức hóa việc không đáp ứng một nghĩa vụ bắt buộc.** Nếu vấn đề liên quan yêu cầu pháp lý không thể miễn trừ, phải xem xét dừng/điều chỉnh hoạt động xử lý, tham vấn chuyên môn và thực hiện thủ tục cần thiết.

### 14.3. Khi nào chuyển cấp?

Cần có tiêu chí chuyển cấp khi: nguy cơ vẫn đang tác động tới chủ thể; phát hiện liên quan dữ liệu trẻ em/nhạy cảm ở phạm vi lớn; containment thất bại; quá hạn có ý nghĩa; người xử lý không đủ thẩm quyền; audit và owner bất đồng về kết quả; có dấu hiệu sự cố hoặc nghĩa vụ thông báo; hoặc tổ chức không thể chứng minh dữ liệu đã được xử lý ở bên nhận.

## 15. Quản lý phụ thuộc và thay đổi trong quá trình khắc phục

Kế hoạch sau audit thường nằm giữa nhiều nhóm và có những phụ thuộc không thể nhìn thấy từ một ticket.

**Ví dụ chuỗi phụ thuộc:**

```mermaid
flowchart LR
    A["Xác minh dữ liệu đã ghi vào log"] --> B["Sửa cấu hình gateway"]
    B --> C["Kiểm tra collector/exports"]
    C --> D["Kiểm thử canary E2E"]
    D --> E["Xác minh độc lập"]
    A --> F["Xem xét token thực cần thu hồi?"]
    F --> G["Ứng phó sự cố và bản sao quá khứ khi cần"]
    G --> E
```

Nếu đội platform chỉ sửa gateway mà không phối hợp với chủ SIEM và đối tác cảnh báo, chuỗi hành động vẫn chưa đầy đủ.

Các thực hành cần có:

- Gắn mỗi action với **dependency, deliverable và owner** rõ.
- Đồng bộ mốc release có đủ thời gian test, migration và rollback.
- Tách **phạm vi sửa mới** với **phạm vi dữ liệu lịch sử**.
- Khi đổi schema/log/permission, cập nhật data inventory, DPIA/PIA hoặc chính sách cần liên quan.
- Mọi thay đổi deadline, owner, severity và tiêu chí đóng phải có lý do, lịch sử và phê duyệt.
- Sau mỗi mốc lớn, đánh giá lại xem thay đổi có tạo rủi ro mới không (ví dụ logging bị tắt làm mất audit quan trọng).

## 16. Theo dõi tiến độ và báo cáo cho quản lý

Một dashboard hữu ích không nên chỉ nói “80% finding đã hoàn thành”. Tỷ lệ đó có thể che một phát hiện cực kỳ nghiêm trọng vẫn chưa xử lý.

### 16.1. Chỉ số theo dõi

| Chỉ số | Cách hiểu đúng | Sai lầm cần tránh |
|---|---|---|
| **Finding theo severity và trạng thái** | Biết số lượng rủi ro cao đang mở, chờ xác minh, đã đóng. | Gộp `IN_PROGRESS` và `CLOSED_VERIFIED`. |
| **Tuổi finding và overdue** | Thời gian từ phát hiện, số quá hạn theo mức ưu tiên. | Đổi deadline nhiều lần để “làm đẹp” KPI. |
| **Containment coverage** | Tỷ lệ finding cần ngăn ngay đã có biện pháp hoạt động. | Nhầm containment với khắc phục triệt để. |
| **Verification pass rate** | Tỷ lệ thử nghiệm đóng có bằng chứng đạt. | Không tính các hạng mục `NOT_VERIFIED` vào mẫu. |
| **Repeat finding rate** | Tỷ lệ sai lệch cùng nguyên nhân tái xuất hiện. | Không tìm nguyên nhân hệ thống. |
| **Evidence quality** | Có test, version, môi trường, owner và traceability. | Chỉ đính kèm ảnh ticket “Done”. |
| **Residual high-risk exposure** | Các rủi ro còn lại quan trọng, có chủ quyết định và hạn. | Chỉ báo cáo số lượng ticket, không nói tác động. |
| **DSAR/retention impact** | Tình trạng xử lý yêu cầu liên quan và dữ liệu quá hạn. | Xem quyền chủ thể là vấn đề phụ sau audit. |

### 16.2. Mẫu tóm tắt điều hành

Một bản tóm tắt nên trả lời:

> Trong kỳ rà soát, có bao nhiêu finding còn mở ở mức cao, những phơi lộ nào đã được containment, những action nào quá hạn hoặc phụ thuộc bên thứ ba, bằng chứng xác minh hiệu lực đã đủ chưa, và ban quản lý cần quyết định điều gì?

Giữ báo cáo **ít dữ liệu định danh nhất có thể**: mô tả loại phát hiện và phạm vi; không đưa tên trẻ, email hay nội dung hồ sơ nhạy cảm vào slide điều hành.

### 16.3. Nhịp kiểm tra

Thay vì một ngày kết thúc audit rồi bỏ quên, nhóm owner nên thống nhất cadence theo rủi ro:

- Điểm nóng/khẩn cấp: giám sát thường xuyên cho đến khi có containment được xác minh.
- Finding đang sửa: xem tiến độ theo sprint/mốc.
- Finding chờ xác minh: đặt lịch người kiểm thử độc lập và môi trường.
- Finding đã đóng: re-test theo trigger như release lớn, thêm vendor, thay SDK, sửa retention hoặc thay quyền.

Cadence cụ thể phải phù hợp tính cấp bách và chính sách, không phải thời hạn pháp luật phổ quát.

## 17. Tình huống xuyên suốt: khắc phục sau audit tại ứng dụng chăm sóc

Một hệ thống giả lập cung cấp lịch hẹn và thông báo cho người đại diện của trẻ vừa được audit. Phát hiện gồm:

- `F-01`: SDK analytics gửi ID hành vi trước khi trạng thái lựa chọn của người dùng được xác định.
- `F-02`: Gateway đôi lúc log header `Authorization` khi xảy ra HTTP 500.
- `F-03`: Bản ghi lịch hẹn cũ vẫn xuất hiện trong archive dù đã qua thời hạn theo chính sách nội bộ được phê duyệt.
- `F-04`: Người đại diện đã hết hiệu lực đôi lúc vẫn xem được bản cache lịch của trẻ trên thiết bị đã đăng nhập trước đó.

**Phạm vi:** dữ liệu và tài khoản thử đều giả lập. Mức nghiêm trọng dưới đây minh họa phương pháp đánh giá, không khẳng định mức rủi ro pháp lý của hệ thống có thật.

### 17.1. Kế hoạch từng finding

| Finding | Containment | Root cause dự kiến cần xác minh | CAPA bền vững | Evidence để đóng |
|---|---|---|---|---|
| F-01 | Dừng analytics không được phép. | SDK khởi tạo trước khi đọc trạng thái lựa chọn. | Thiết kế consent gate tập trung, kiểm thử từ chối/rút lại trên mobile/web, kiểm kê SDK. | Network/storage test không phát tracking khi chưa đủ điều kiện; vendor review dữ liệu đã nhận. |
| F-02 | Tắt raw header capture, hạn chế log access, đánh giá token lịch sử. | Cấu hình debug và thiếu chốt schema tại gateway. | Header denylist/allowlist phù hợp, test canary source→collector→sink, review release. | Canaries không có ở logs/trace/SIEM/alert; event vận hành vẫn đủ. |
| F-03 | Ngừng tạo bản archive thừa, giới hạn truy cập dữ liệu cũ. | Retention matrix không bao phủ archive và backup. | Inventory, TTL/cleanup, retention owner, test restore và xử lý ngoại lệ. | Dữ liệu thử quá hạn không còn truy cập được ở các kho phải xóa; ngoại lệ lưu có căn cứ. |
| F-04 | Thu hồi quyền, yêu cầu làm mới phiên và hạn chế cache cũ khi có thể. | Cache không phân vùng/không kiểm tra lại quan hệ. | Cache theo account/subject, invalidation, quyền theo đối tượng, test offline và đổi quan hệ. | Tài khoản có quan hệ hết hiệu lực không đọc được dữ liệu test sau xử lý theo chính sách. |

### 17.2. Ví dụ CAPA chi tiết cho F-02

**Phát hiện:** Header bí mật có thể được gửi qua log trong luồng lỗi, ảnh hưởng bảo mật thông tin và quyền riêng tư.

**Ngay lúc tiếp nhận:** Security đánh giá có token thật từng được ghi hay chưa, cần thu hồi/đổi token, có cần kích hoạt incident response không. Platform hạn chế nguồn ghi và quyền truy cập log; thu bằng chứng đã che.

**Nguyên nhân:** Không vội kết luận do một nhân viên. Xem cấu hình gateway, biến môi trường, middleware và collector để xác minh vì sao raw header được ghi và vì sao test không phát hiện.

**Hành động lâu dài:** Áp dụng schema allowlist cho event vận hành; loại secret từ nguồn, có chốt kiểm tra collector; test canary khi bật chế độ lỗi/timeout/debug; kiểm soát thay đổi cấu hình.

**Test nghiệm thu:** Gửi fixture chứa `SYNTHETIC_TOKEN_TEST_ONLY` qua các trường hợp 401, 403, 500 và timeout trong staging; truy vấn tất cả sink liên quan và alert sandbox. **Positive assertion:** vẫn có event code, status và request ID; **negative assertion:** không có marker ở bất kỳ sink ngoài phạm vi. Kiểm thử phân quyền đọc raw logs riêng.

**Dữ liệu quá khứ:** Đánh giá sao chép sang SIEM, backup, exports và vendor; giải quyết theo incident/retention và nghĩa vụ phù hợp. Không tuyên bố “đã xóa” khi chưa có bằng chứng.

**Đóng:** Người có thẩm quyền review báo cáo test, bằng chứng triển khai, phạm vi quá khứ và rủi ro còn lại; nếu một sink chưa kiểm, giữ `NOT_VERIFIED` và action còn mở.

### 17.3. Ví dụ một phiếu nghiệm thu

```text
Finding: F-02
Action scope: Gateway, collector, log sink, alert pipeline
Release/config version: [phiên bản đã kiểm]
Test fixture: synthetic tokens only
Positive test (security event remains): PASS
Negative test (token not in gateway log): PASS
Negative test (token not in collector): PASS
Negative test (token not in SIEM): PASS
Negative test (token not in alert): PASS
Access restriction on raw logs: PASS
Historical data/backup review: NOT_VERIFIED
Root cause analysis reviewed: PASS
Residual risk decision: PENDING
Closure decision: NOT ELIGIBLE FOR CLOSED_VERIFIED
Evidence owner: [chức danh được giao]
Independent verifier: [chức danh được giao]
```

Phiếu là **minh họa**, không phải kết quả kiểm thử thực tế. Các trường chưa xác minh phải còn hiển thị để người quản lý không nhầm toàn bộ vấn đề đã được xử lý.

## 18. Cách tổ chức kiểm thử sau khắc phục

Một chiến lược kiểm chứng tốt nên gồm:

1. **Test đúng phát hiện ban đầu:** tái hiện tình huống với dữ liệu giả và chứng minh khác biệt trước/sau.
2. **Test âm tính:** actor không quyền, người từ chối theo dõi, dữ liệu hết TTL, request chứa PII không cần thiết.
3. **Test dương tính:** tính năng hợp pháp vẫn hoạt động, audit sự kiện cần thiết vẫn được ghi.
4. **Test ranh giới:** API gateway, microservice, SDK, queue, log, cache, backup và nhà cung cấp liên quan.
5. **Test hồi quy:** trường hợp khác sử dụng chung thư viện/cấu hình không tái xuất lỗi.
6. **Test trên môi trường mục tiêu:** staging và bằng chứng deployment production phù hợp, vì cấu hình có thể khác.
7. **Kiểm tra bằng chứng độc lập:** người xác minh có quyền truy cập đủ nhưng không lấy dữ liệu thật ngoài phạm vi.
8. **Test theo thời gian:** retention, TTL, tự tắt debug hoặc tự thu hồi quyền sau thời gian quy định.
9. **Re-test sau thay đổi:** khi cập nhật SDK, policy, vùng lưu, đối tác hoặc mô hình dữ liệu.

### 18.1. Ví dụ checklist test theo dạng Gherkin

```gherkin
Feature: No sensitive tokens in operational logs after remediation

  Scenario: An API error is logged without the secret
    Given an isolated test user and a synthetic bearer token
    When the request triggers the approved test error path
    Then the operational error event is available for troubleshooting
    And the synthetic token is absent from application logs
    And the synthetic token is absent from gateway and collector logs
    And the synthetic token is absent from SIEM and alert outputs

  Scenario: Logging configuration changes
    Given the approved event schema and gateway configuration
    When a new deployment is prepared
    Then the logging contract check succeeds
    And unauthorized raw-header capture remains disabled
```

Không dùng token thật trong fixture hoặc đưa token vào CI log khi test thất bại. Tự động hóa cần báo lỗi bằng **mã test, sink và tên loại dữ liệu**, không phải in lại giá trị bí mật.

## 19. Điều kiện đóng finding và kiểm tra sau đóng

Một finding chỉ nên ở trạng thái **đã khắc phục được xác minh** khi tất cả điều kiện áp dụng dưới đây có bằng chứng:

- Phạm vi, tiêu chí và nguyên nhân của finding được giải thích rõ.
- Biện pháp containment (nếu cần) đã được thực hiện và có hiệu lực.
- Các action được duyệt đã triển khai ở môi trường liên quan và có version/mốc kiểm tra.
- Test chứng minh sai lệch đã được xử lý **ở nguồn và những downstream liên quan**, trong khi chức năng hợp lệ vẫn hoạt động.
- Các bản sao quá khứ hoặc nghĩa vụ xử lý sự cố/quyền chủ thể được giải quyết hoặc quản lý rõ theo căn cứ phù hợp.
- Những phát hiện còn tồn, giới hạn kỹ thuật hoặc ngoại lệ được ghi nhận và chuyển cấp đúng thẩm quyền.
- Đã có kiểm tra độc lập theo mức rủi ro và người có thẩm quyền quyết định đóng.
- Hệ thống có kiểm soát ngăn tái diễn và trigger re-test.

**Không được đóng chỉ vì ticket có trạng thái “Resolved”**. Nếu testing cho thấy lỗi chỉ được che trong dashboard mà token vẫn nằm tại collector hoặc backup, finding chưa đạt.

### 19.1. Đóng và mở lại

- **Đóng theo bằng chứng:** `CLOSED_VERIFIED` gắn với ngày, người phê duyệt, link tới các phép kiểm và rủi ro còn lại được xem xét.
- **Mở lại:** lỗi tái diễn, bằng chứng đóng không còn đúng sau thay đổi, phát hiện thiếu phạm vi, hoặc điều kiện ngoại lệ hết hạn.
- **Tạo finding liên quan:** nếu xuất hiện nguyên nhân mới hoặc hệ thống độc lập, có thể tạo finding mới nhưng phải liên kết tới bản cũ để thống kê repeat finding có ý nghĩa.

### 19.2. Theo dõi hiệu lực dài hạn

Một thay đổi có thể PASS ngay khi deploy nhưng thất bại sau khi thêm SDK, chuyển vendor hoặc điều chỉnh quyền. Thêm kiểm tra theo sự kiện thay đổi, phát hiện drift và chu kỳ review tùy rủi ro. **Đóng finding không đồng nghĩa ngừng quản trị kiểm soát.**

## 20. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| “Audit phát hiện 20 lỗi, chia đều cho 20 người.” | Không tính độ nghiêm trọng, nguyên nhân chung và phụ thuộc. | Ưu tiên theo tác động/quy mô/khả năng và gom chương trình khắc phục có liên kết. |
| “Đã có PR merge nên có thể đóng.” | Không chứng minh deployment, downstream và hiệu lực. | Cần E2E tests và xác minh độc lập. |
| “Sửa banner consent là xong.” | SDK vẫn có thể gửi dữ liệu trước lựa chọn hoặc sau rút lại. | Test network/storage/vendor theo trạng thái consent. |
| “Xóa một log là không còn rò rỉ.” | Backup, SIEM, alert và export có thể giữ bản sao. | Data map các sink, xử lý dữ liệu quá khứ và rủi ro còn lại. |
| “Người sửa code tự xác nhận hoàn thành.” | Thiếu độc lập và dễ bỏ sót phạm vi. | Reviewer/verifier theo mức rủi ro. |
| “Đặt thời hạn bằng nhau cho mọi finding.” | Nghĩa vụ và tác động khác nhau. | Hạn theo severity, yêu cầu bắt buộc, containment và năng lực xác minh. |
| “Nguyên nhân là nhân viên bất cẩn.” | Không sửa quy trình, default và thiếu test. | RCA xem hệ thống kiểm soát và con người. |
| “Đã mã hóa dữ liệu nên giữ vô thời hạn cũng được.” | Mã hóa không thay mục đích và giới hạn lưu giữ. | Retention matrix và test xóa theo kho. |
| “Cho phép ngoại lệ là tuân thủ.” | Chấp nhận rủi ro nội bộ không miễn nghĩa vụ pháp lý. | Rà soát thẩm quyền, nghĩa vụ và phương án thay thế. |
| “Báo cáo điều hành cần mọi dữ liệu để minh chứng.” | Tạo bản sao mới của PII, token hoặc dữ liệu trẻ em. | Che định danh, dẫn nguồn bằng chứng có phân quyền. |
| “Đã đóng audit thì không cần kiểm tra nữa.” | Lỗi có thể quay lại khi nâng cấp SDK hoặc thay kiến trúc. | Re-test trigger và giám sát drift. |

## 21. Bài tập thực hành

### Bài tập 1 — Tìm thiếu sót của kế hoạch

Một action được mô tả như sau:

```text
Finding: Hồ sơ cũ vẫn còn trong log.
Action: Developer xóa dữ liệu.
Deadline: Cuối tháng.
Status: Done.
```

**Câu hỏi:** Kế hoạch thiếu gì?

**Gợi ý trả lời:** Chưa xác định loại log, dữ liệu nào, chủ thể và kho bị ảnh hưởng, nguyên nhân, người chịu trách nhiệm cuối, containment, thời hạn có mốc cụ thể, cách xóa tại bản sao/backup, bằng chứng triển khai, phép thử tái kiểm tra, quyền truy cập, rủi ro còn lại và người có thẩm quyền đóng. Phải dùng thời hạn được phê duyệt phù hợp mức độ và nghĩa vụ thực tế.

### Bài tập 2 — Khi nào có thể đóng?

Một phiên bản mới đã ngừng gửi dữ liệu analytics khi người dùng từ chối. Test UI và network staging PASS, nhưng nhóm chưa biết nhà cung cấp đã giữ dữ liệu được gửi trước đây bao lâu.

**Gợi ý trả lời:** Biện pháp ngăn thu thập mới có thể được xem là đã triển khai/kiểm chứng trong phạm vi test, nhưng **phần xử lý dữ liệu quá khứ chưa được xác minh**. Finding hoặc action tương ứng không được đánh dấu khắc phục hoàn toàn nếu tiêu chí đóng bao gồm xử lý dữ liệu đã thu thập; cần vendor review, đánh giá nghĩa vụ và lưu trạng thái còn mở/ngoại lệ hợp lệ.

### Bài tập 3 — Đánh giá root cause

Một thư viện tracing tự ghi `url.full` cùng query chứa thông tin nhạy cảm. Team chỉ cấu hình dashboard ẩn query.

**Gợi ý trả lời:** Đây là biện pháp che ở lớp hiển thị, không ngăn dữ liệu tại nguồn hoặc collector. Cần kiểm tra instrumentation, gateway, exporter, sink, sao lưu và alert; thay đổi contract/attribute capture, bổ sung test canary, hạn lưu và xử lý dữ liệu đã lưu.

### Bài tập 4 — Quyền của trẻ em và dữ liệu nhạy cảm

Audit phát hiện nhân viên cơ sở A xem được một số hồ sơ nhạy cảm của trẻ tại cơ sở B qua endpoint export hàng loạt. Nhóm đề xuất tắt nút export trên giao diện.

**Gợi ý trả lời:** Phải chặn ở backend theo tenant, quan hệ, phạm vi trường và quyền export; rà soát truy cập quá khứ, áp dụng containment, kiểm thử thay `child_id`/`tenant_id`, phân biệt vai trò xem và export, xem khả năng xử lý sự cố nếu có truy cập thực. Đổi UI không đủ để xác nhận khắc phục.

### Bài tập 5 — Rủi ro có thể chấp nhận?

Một hệ thống phải giữ một tập bản ghi audit theo nghĩa vụ đã được xác định, nhưng kế hoạch ban đầu dự kiến “xóa toàn bộ logs” để đáp ứng yêu cầu khắc phục.

**Gợi ý trả lời:** Không thực hiện xóa máy móc. Phân biệt logs vận hành dư thừa với audit có nghĩa vụ giữ, giới hạn quyền truy cập và nội dung, thời hạn theo căn cứ, xử lý quyền chủ thể/ngoại lệ phù hợp. Sửa lại kế hoạch để đạt cả mục đích bảo vệ riêng tư và yêu cầu chứng cứ bắt buộc.

## 22. Checklist quản trị khắc phục sau audit

- [ ] Mỗi finding có mã duy nhất, tiêu chí, mô tả thực trạng và bằng chứng nguồn.
- [ ] Đã xác định dữ liệu/chủ thể/mục đích/hệ thống/bên nhận bị ảnh hưởng.
- [ ] Đã kiểm tra nguy cơ tiếp diễn và quyết định containment hoặc incident response khi cần.
- [ ] Có đánh giá severity, tính cấp bách, độ bất định và nghĩa vụ áp dụng.
- [ ] Có root cause được xác minh, không dừng ở triệu chứng hoặc quy trách nhiệm cá nhân chung chung.
- [ ] Kế hoạch phân biệt correction, corrective action và preventive action.
- [ ] Mỗi action có owner, accountable owner, milestone, deadline, dependency và kết quả mong đợi.
- [ ] Đã đưa log, cache, queue, backup, archive, thiết bị và đối tác vào phạm vi phù hợp.
- [ ] Tiêu chí nghiệm thu có positive/negative assertions và môi trường kiểm thử cụ thể.
- [ ] Bằng chứng gồm triển khai, kiểm thử hiệu lực và kết quả xem xét độc lập.
- [ ] Đã xem xét dữ liệu quá khứ, quyền chủ thể, minh bạch và thông báo khi phát sinh nghĩa vụ.
- [ ] Ngoại lệ/rủi ro còn lại có thẩm quyền, căn cứ, thời hạn và kế hoạch xử lý; không bị ghi nhầm là đã khắc phục.
- [ ] Báo cáo điều hành tập trung vào rủi ro và các quyết định còn cần, tránh đưa dữ liệu nhạy cảm.
- [ ] Có cơ chế cảnh báo quá hạn, thay đổi mục đích/bên nhận hoặc kiểm soát drift.
- [ ] Finding chỉ đóng khi đạt tiêu chí được duyệt, có người xác minh và hồ sơ truy xuất.
- [ ] Có lịch review/re-test sau khi đóng để ngăn tái diễn.

## 23. Ghi nhớ cốt lõi

**Kế hoạch khắc phục sau audit là một vòng kiểm soát có bằng chứng**, không phải danh sách ticket. Một finding được xử lý bền vững khi tổ chức đã **giảm nguy cơ đang xảy ra, sửa sai lệch, loại nguyên nhân, kiểm soát bản sao/dữ liệu đã bị ảnh hưởng, kiểm chứng hiệu lực và có cơ chế phát hiện tái diễn**.

Khi nhận một finding quyền riêng tư, hãy tự hỏi: **“Dữ liệu của ai có thể bị ảnh hưởng, điều gì cần dừng ngay, nguyên nhân thực sự là gì, ai sẽ sửa, bằng chứng nào chứng minh toàn bộ dòng dữ liệu đã an toàn hơn và ai có thẩm quyền quyết định đóng?”** Câu trả lời rõ ràng cho từng phần sẽ biến báo cáo audit thành cải thiện thực tế.

### Tài liệu định hướng tìm hiểu thêm

- **ISO 19011 — Guidelines for auditing management systems:** hướng dẫn tổ chức audit, bằng chứng và theo dõi sau đánh giá.
- **ISO/IEC 27001 và ISO/IEC 27002:** nguồn tham khảo về quản lý điểm không phù hợp, hành động khắc phục và các kiểm soát bảo mật liên quan.
- **NIST Privacy Framework:** định hướng quản lý rủi ro quyền riêng tư, trách nhiệm và giám sát các hoạt động xử lý.
- **NIST SP 800-53 — Assessment, Audit and Accountability, Risk Assessment, Program Management:** các nhóm kiểm soát có thể tham khảo khi thiết kế bằng chứng và theo dõi khắc phục.
- **OWASP ASVS và các Cheat Sheet liên quan:** gợi ý xác minh kỹ thuật đối với xác thực, quyền truy cập, logging và bảo vệ dữ liệu.

Các tài liệu trên hỗ trợ phương pháp. Đối với mỗi phát hiện thực tế, cần kiểm tra **nghĩa vụ pháp luật hiện hành, hợp đồng, quy trình xử lý sự cố và thẩm quyền quyết định rủi ro của tổ chức** trước khi kết luận đã khắc phục và đóng.
