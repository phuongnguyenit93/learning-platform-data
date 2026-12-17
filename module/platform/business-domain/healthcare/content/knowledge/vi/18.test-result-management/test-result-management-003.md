# Trạng thái kết quả từ đang xử lý đến sơ bộ, duyệt và phát hành

> **Trọng tâm bài học:** Tách bốn trục dữ liệu, duyệt, phát hành và giao nhận để xác định đúng bản báo cáo, người chịu trách nhiệm và bằng chứng tại từng thời điểm. **Nguyên tắc cốt lõi:** Duyệt gắn với snapshot cố định; mọi lệnh phát hành phải kiểm tra lại đúng phiên bản và quyền hiện tại, không suy từ “đã xong” sang “được xem” hay “đã thanh toán”.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bốn trục trạng thái và xác định đối tượng mà mỗi trục mô tả.
- Thiết kế hợp đồng chuyển trạng thái gồm đầu vào, kiểm tra quyền/phiên bản và bằng chứng đầu ra.
- Kiểm chứng snapshot được duyệt vẫn khớp với bản yêu cầu phát hành, kể cả khi có thay đổi đồng thời.
- Xử lý sự kiện trùng, đến muộn và thu hồi quyền mà không ghi đè lịch sử hoặc tạo thêm tác dụng nghiệp vụ.
- Lập bảng trạng thái, điều kiện nghiệm thu và bàn giao ngoại lệ đầu-cuối, tách riêng bằng chứng giao nhận và tài chính.

## 1. Phạm vi và câu hỏi nghiệp vụ

Trong quản lý kết quả, một nhãn “xong” không đủ để trả lời: dữ liệu nào đã về, ai đang chịu trách nhiệm, phiên bản nào đã được duyệt, ai được xem và bản nào đã thực sự được chuyển tới nơi nhận. Bài này mô hình hóa các câu hỏi ấy dưới góc nhìn vận hành dữ liệu y tế của `BUSINESS_DOMAIN_HEALTHCARE`, từ hồ sơ, lịch, lượt, chỉ định, kết quả đến liên kết viện phí/bảo hiểm.

Đây là **mô hình hành chính trừu tượng với dữ liệu giả lập**. Các quyết định chuyên môn, nếu có trong hệ thống thực, được coi là đầu vào của người có thẩm quyền; bài không đưa ra tiêu chí chuyên môn, điều kiện xét nghiệm, giá trị lâm sàng hay hướng dẫn chẩn đoán, điều trị. Các vai trò, mốc và quy tắc dưới đây là chính sách giả định của cơ sở học tập, không phải quy định pháp luật hoặc quy trình áp dụng chung.

Kiến thức BA nền tảng như phân tích stakeholder, đặc tả use case và tổ chức backlog đã có trong `BUSINESS_ANALYSIS`. Trọng tâm ở đây là ngữ nghĩa dữ liệu, ranh giới trách nhiệm và bằng chứng để đặc tả đúng vòng đời kết quả.

## 2. Xác định đối tượng trước khi đặt nhãn

Một người có thể có nhiều lịch, lượt, chỉ định và báo cáo. Không dùng mã người bệnh hoặc mã lượt làm khóa duy nhất cho kết quả.

| Đối tượng | Câu hỏi được trả lời | Không được suy ra chỉ từ đối tượng này |
| --- | --- | --- |
| Hồ sơ giả lập `PAT-DEMO-031` | Dữ liệu thuộc chủ thể nào? | Có bao nhiêu báo cáo đã phát hành |
| Lịch hẹn `APT-031` | Một cuộc hẹn đã được lập hoặc đổi ra sao? | Dịch vụ đã thực hiện, đã có kết quả |
| Lượt `ENC-031` | Các hoạt động thuộc lần tiếp nhận nào? | Tất cả chỉ định đều hoàn thành |
| Chỉ định `ORD-031` | Yêu cầu nghiệp vụ nào cần được theo dõi? | Báo cáo đã được duyệt hoặc đã thu tiền |
| Nhiệm vụ xử lý `TASK-031` | Ai đang nhận phần việc hành chính nào? | Nội dung báo cáo được phép công bố |
| Mục kết quả `ITEM-A`, `ITEM-B` | Thành phần dữ liệu nào được nguồn cung cấp? | Toàn bộ báo cáo đã hoàn chỉnh |
| Báo cáo `RPT-031` và bản `v1`, `v2` | Nhóm dữ liệu, tệp và tham chiếu cụ thể nào đang được quản lý? | Mọi người nhận đã nhìn thấy đúng bản |
| Lần phát hành `REL-031` | Bản nào được cho phép đưa tới phạm vi người nhận nào? | Đã giao thành công hoặc đã được đọc |
| Giao nhận `DEL-031` | Lần chuyển nào được gửi, nhận hoặc xác nhận? | Nghĩa vụ thanh toán đã được quyết toán |

Trong FHIR R4, `DiagnosticReport` mô tả báo cáo và có thể tham chiếu các `Observation` thành phần; đối tượng yêu cầu là phần liên kết khác. Đây là cơ sở để không gom yêu cầu, từng mục dữ liệu và báo cáo vào một bản ghi duy nhất. Bài chỉ mượn ranh giới dữ liệu, không sử dụng nội dung chuyên môn của các tài nguyên này. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

**Đơn vị quyết định trong bài:** một phiên bản báo cáo cùng danh sách phiên bản thành phần, tệp và tham chiếu được đóng băng thành một gói dữ liệu, gọi là **snapshot**. Phê duyệt “RPT-031” mà không xác định snapshot là chưa đủ rõ.

## 3. Bốn trục trạng thái thay cho một cột “hoàn thành”

Các mã viết hoa trong bảng là tên nội bộ của mô hình học tập, không phải mã FHIR.

| Trục | Các giá trị minh họa | Ý nghĩa vận hành |
| --- | --- | --- |
| Dữ liệu của một phiên bản | `PROCESSING`, `PRELIMINARY`, `READY_FOR_REVIEW` | Đang tiếp nhận/xử lý; đã có bản sơ bộ được nguồn có thẩm quyền xác nhận; đã được người có trách nhiệm gửi vào quy trình duyệt |
| Quy trình duyệt của snapshot | `NOT_REQUESTED`, `REQUESTED`, `RETURNED`, `APPROVED`, `INVALIDATED` | Chưa xin duyệt; đang chờ; bị trả lại; được duyệt đúng gói; gói hiện hành không còn được quyết định đó bao phủ |
| Khả năng cung cấp một bản qua một phạm vi phát hành | `NOT_RELEASED`, `RELEASED`, `RESTRICTED`, `SUPERSEDED` | Chưa phát hành; đã mở theo phạm vi được phép; đang bị hạn chế; đã có bản thay thế được liên kết rõ |
| Giao nhận cho từng đích | `QUEUED`, `SENT`, `ACKNOWLEDGED`, `FAILED` | Đã vào hàng; đã chuyển; có xác nhận theo hợp đồng giao nhận; thất bại cần xử lý |

`PRELIMINARY` ở trục nội bộ chỉ được thiết lập từ sự kiện có thẩm quyền và đúng phạm vi. Không tự sinh nhãn này vì “đã nhận được ít nhất một tệp”. Trạng thái `READY_FOR_REVIEW` không khẳng định nội dung đạt yêu cầu chuyên môn; nó ghi nhận người có trách nhiệm đã gửi đúng snapshot vào hàng đợi duyệt.

Chính sách giả định của bài chỉ cho phép phát hành ra phạm vi người nhận đã định sau khi snapshot được duyệt. Bản sơ bộ chỉ xuất hiện trong phạm vi công việc nội bộ được cấp quyền. Một cơ sở khác có thể có cơ chế phát hành bản sơ bộ riêng; khi đó phải đặc tả riêng quyền, nhãn, phạm vi và nghĩa vụ thông báo, không ngầm dùng quy tắc của bài.

Các tổ hợp sau hoàn toàn có thể xuất hiện:

- `READY_FOR_REVIEW + APPROVED + NOT_RELEASED`: duyệt xong, chưa có hành động phát hành.
- `READY_FOR_REVIEW + APPROVED + RELEASED`, giao nhận `FAILED`: đã phát hành nhưng một kênh chuyển thất bại.
- `v1` đã phát hành trong lịch sử, `v2` đang xử lý: không được hiển thị `v2` như bản đã được duyệt chỉ vì cùng mã báo cáo.
- Bản phát hành vẫn tồn tại nhưng người đang truy cập không còn quyền: dữ liệu không biến mất khỏi lịch sử; yêu cầu truy cập hiện tại bị từ chối và lưu vết.

`INVALIDATED` ở bảng trên là kết quả đánh giá độ bao phủ đối với gói hiện hành khi nó đã đổi, không được dùng để xóa quyết định `APPROVED` hợp lệ của snapshot cũ. Màn hình phải giữ cả quyết định lịch sử lẫn lý do bản hiện hành chưa được bao phủ.

Một cờ chặn `hold` có thể dùng kèm lý do, người đặt và người có quyền gỡ. Không biến nó thành nhãn “khác” để che mất trạng thái thực hoặc dùng tự động thay cho quyết định chuyên môn.

## 4. Sơ đồ chuyển trạng thái và điểm quyết định

```mermaid
flowchart TD
    A[Phiên bản đang xử lý] -->|Sự kiện nguồn được chấp nhận| B[Bản sơ bộ nội bộ]
    B -->|Người phụ trách gửi snapshot| C[Chờ duyệt đúng snapshot]
    C -->|Trả lại kèm lý do| D[Chờ sửa và tạo bản kế tiếp]
    D --> A
    C -->|Người có quyền chấp thuận| E[Snapshot được duyệt]
    E -->|Kiểm tra lại phiên bản và quyền| F[Phát hành theo phạm vi]
    F --> G[Theo dõi giao nhận từng đích]
    E -->|Có thay đổi thuộc phạm vi duyệt| H[Bản mới chưa được duyệt]
    H --> A
    F -->|Có yêu cầu sửa sau phát hành| I[Giữ lịch sử và mở luồng bản thay thế]
    I --> A
```

Mũi tên sửa không có nghĩa là ghi đè bản cũ hoặc xóa lần duyệt cũ. `v1` tiếp tục là snapshot đã từng được quyết định; `v2` có vòng đời riêng. Trạng thái tổng hợp trên màn hình phải nói rõ đang mô tả **bản hiện hành**, **bản đã phát hành gần nhất** hay **lần giao nhận cụ thể**.

Ví dụ màn hình dưới đây thuộc ca độc lập `RPT-SCREEN-101`, không phải `RPT-031` ở mục 7; các bản và lần phát hành của hai ca không liên quan:

```text
Báo cáo: RPT-SCREEN-101
Bản hiện hành: v3 / chờ duyệt
Bản phát hành gần nhất: v2 / lần REL-SCREEN-101 / đang có hiệu lực trong phạm vi nội bộ A
Giao nhận của REL-SCREEN-101 tới đích PORTAL-SCREEN-A: chờ xác nhận
Cảnh báo hành chính: có bản mới, chưa được phép cung cấp như bản đã duyệt
```

Tên “bản hiện hành” không tự quyết định bản người dùng được xem. Việc chọn bản hiển thị phải xét mục đích, phạm vi phát hành, quyền hiện tại và tình trạng hạn chế.

### 4.1. Hợp đồng cho mỗi lần chuyển trạng thái

| Lệnh hoặc sự kiện | Đầu vào phải xác định | Kiểm tra hành chính | Bằng chứng sau khi chấp nhận |
| --- | --- | --- | --- |
| Tiếp nhận dữ liệu | Nguồn, mã sự kiện, báo cáo, phiên bản nguồn, tham chiếu thành phần | Nguồn đã được nhận diện; đúng báo cáo/chỉ định; không lặp hoặc xung đột | Biên nhận sự kiện, liên kết nguồn, kết quả tiếp nhận |
| Đánh dấu sơ bộ nội bộ | Bản đích và sự kiện/quyết định được phép | Người hoặc hệ thống gửi được cấp quyền trong phạm vi đó | Ai xác nhận, bản nào, lúc nào, căn cứ nào |
| Gửi duyệt | Snapshot và danh sách phiên bản thành phần/tệp | Không còn thay đổi chưa gắn bản; vai trò gửi hợp lệ; không có chặn áp dụng | Mã yêu cầu duyệt và snapshot cố định |
| Trả lại | Yêu cầu duyệt, lý do hành chính, người nhận xử lý | Người trả lại có quyền; yêu cầu vẫn ở bản mong đợi | Quyết định trả lại và phần việc tiếp theo |
| Duyệt | Snapshot, mã yêu cầu, quyết định người có thẩm quyền | Đúng đối tượng, phiên bản, phạm vi; phân tách vai trò theo chính sách | Quyết định duyệt bất biến và tham chiếu gói được duyệt |
| Phát hành | Snapshot đã duyệt, tập người nhận, mục đích, kênh | Kiểm tra quyền tại thời điểm ghi nhận; không có thay đổi/chặn làm mất hiệu lực | Mã phát hành, phạm vi, bản chính xác, thời điểm hiệu lực |
| Gửi hoặc thử lại | Mã phát hành, đích, mã thông điệp, số lần thử | Không tự mở rộng người nhận; không tạo lần phát hành mới do lỗi truyền | Nhật ký thử, kết quả, xác nhận nếu có |

Các kiểm tra trên chỉ kiểm soát dữ liệu và quyền. Chúng không được dùng để hệ thống tự tuyên bố nội dung chuyên môn đã đúng.

### 4.2. Những bất biến nên đặc tả

1. Một quyết định duyệt chỉ bao phủ snapshot được trỏ tới, không bao phủ mọi phiên bản về sau.
2. Không phát hành bản khác với bản nằm trong quyết định duyệt có hiệu lực cho yêu cầu đó.
3. Không dùng quyền đã có lúc mở màn hình thay cho quyết định quyền lúc thực hiện lệnh.
4. Không đổi quá trình giao nhận thành trạng thái duyệt hoặc ngược lại.
5. Không xóa dấu vết một lần phát hành chỉ vì mở một bản sửa.
6. Không dùng trạng thái báo cáo để suy ra đã thu tiền, bảo hiểm đã chấp nhận hoặc hoàn tiền đã chi.
7. Retry cùng hành động nghiệp vụ không tạo thêm báo cáo, lần phát hành hay khoản phí; nhật ký kỹ thuật vẫn có thể có nhiều lần thử.

## 5. Phiên bản dữ liệu, phiên bản quyền và vai trò

### 5.1. Snapshot phải gồm những gì?

Ví dụ gói `SNAP-031-v2` gồm:

```text
report_id = RPT-031
report_version = v2
order_ref = ORD-031
encounter_ref = ENC-031
subject_ref = PAT-DEMO-031
items = [ITEM-A@v2, ITEM-B@v1]
attachments = [FILE-DEMO@v2]
source_links = [SRC-EV-101, SRC-EV-102]
snapshot_digest = HASH-DEMO-02
```

Mã băm minh họa `HASH-DEMO-02` giúp nhận biết gói thay đổi, không chứng minh nguồn trung thực, nội dung đúng hay người gửi có quyền. Tệp hiển thị/PDF và liên kết thành phần nằm trong gói duyệt của chính sách giả định này. Thay tệp hoặc thay tham chiếu trong gói tạo bản mới; không duyệt bản cấu trúc rồi âm thầm phát hành tệp khác.

Các thay đổi ngoài gói, như gán lại nhân viên phụ trách hàng đợi, có thể không cần duyệt lại nội dung. BA cần nêu danh mục trường và phạm vi quyết định, thay vì mặc định mọi thay đổi đều giống nhau. Đổi chủ thể, chỉ định hay liên kết phiên bản trong gói là thay đổi thuộc phạm vi duyệt ở ví dụ này, không phải sửa nhãn giao diện.

### 5.2. Ba khái niệm phiên bản không thay thế nhau

| Phiên bản | Ví dụ | Công dụng |
| --- | --- | --- |
| Nội dung | `RPT-031@v2` | Xác định đối tượng đang được quyết định |
| Chính sách quyền | `POLICY-RESULT@p7` | Giải thích bộ quy tắc đã được dùng khi cho phép/từ chối |
| Phân công/ủy quyền của tác nhân | `GRANT-045@g3` | Chứng minh phạm vi quyền của người thực hiện tại thời điểm lệnh được ghi nhận |

Lưu mã chính sách chưa đủ: quyết định quyền cần gắn hành động, người thực hiện, đối tượng, phạm vi cơ sở/đơn vị, mục đích và thời điểm kiểm tra. Nếu người dùng mất quyền sau khi mở màn hình, lệnh phát hành phải kiểm tra lại và có thể bị từ chối.

Thu hồi quyền về sau không tự xóa quyết định duyệt hợp lệ đã tồn tại trước đó. Nếu chính sách cơ sở yêu cầu đình chỉ các bản liên quan, đó là một hành động quản trị riêng, có phạm vi và bằng chứng. Ngược lại, một quyền cũ không được dùng để cho phép truy cập mới.

### 5.3. Ma trận trách nhiệm giả định

| Vai trò | Có thể làm trong phạm vi được giao | Không mặc nhiên được làm |
| --- | --- | --- |
| Tiếp nhận dữ liệu | Nhận sự kiện, xử lý liên kết lỗi, chuyển việc cần xác minh | Duyệt nội dung hoặc phát hành |
| Người phụ trách hồ sơ kết quả | Chuẩn bị gói, gửi duyệt, tiếp nhận yêu cầu trả lại | Tự cấp quyền hoặc sửa lịch sử đã duyệt |
| Người duyệt được chỉ định | Chấp nhận/trả lại đúng snapshot theo thẩm quyền | Duyệt mọi cơ sở hoặc mọi phiên bản tương lai |
| Người/hệ thống phát hành | Kiểm tra điều kiện hành chính và phát hành đúng phạm vi | Bỏ qua chặn, đổi người nhận tùy ý |
| Điều phối ngoại lệ | Phân công xử lý lỗi liên kết, yêu cầu hạn chế có phê duyệt | Tự hợp nhất hồ sơ hoặc xóa bản phát hành |
| Kiểm soát truy vết | Xem nhật ký theo nhiệm vụ và quyền riêng | Mặc nhiên xem toàn bộ nội dung hoặc sửa nhật ký |

Trong tình huống của bài, người chuẩn bị và người duyệt là hai tác nhân khác nhau. Đây là lựa chọn phân tách nhiệm vụ của ví dụ, không phải khẳng định mọi hệ thống có cùng ma trận. Tài khoản tích hợp cũng là tác nhân có phạm vi quyền, không phải ngoại lệ “hệ thống nên được làm tất cả”.

## 6. Nguồn sự kiện, thứ tự và đồng thời

### 6.1. Một phong bì sự kiện tối thiểu

```text
event_id: SRC-EV-102
source_system: SOURCE-DEMO-A
source_entity: RPT-031
source_version: 2
source_sequence: 102
event_type: PRELIMINARY_DECLARED
occurred_at: 09:02+07:00
received_at: 09:05+07:00
recorded_at: 09:06+07:00
correlation_id: FLOW-031
actor_ref: ACTOR-DEMO-INPUT
payload_ref: SNAP-031-v2
```

Các mốc giờ này thuộc cùng một ngày giả lập. `occurred_at` là thời điểm nguồn khai báo sự kiện xảy ra; `received_at` là lúc cổng nhận được; `recorded_at` là lúc sự kiện được lưu thành công. Một sự kiện được nhận có thể còn ở hàng cách ly và chưa làm thay đổi trạng thái nghiệp vụ. Khi cần, lưu thêm thời điểm chấp nhận áp dụng và lý do.

Tại 09:04, hệ thống đích chưa thể biết sự kiện chỉ đến lúc 09:05. Báo cáo “hệ thống đã biết gì lúc 09:04” phải dựa trên thời điểm biết/ghi nhận, không lấy `occurred_at` rồi ghi đè lịch sử quá khứ. Một báo cáo hồi cứu theo thời điểm nguồn có thể trình bày khác, nhưng phải ghi rõ cách nhìn và mốc cắt dữ liệu.

### 6.2. Không dùng “tin đến sau thắng”

- **Gửi trùng:** cùng `source_system + event_id`, cùng nội dung thì trả lại kết quả tiếp nhận trước, không tạo bản nghiệp vụ mới. Vẫn có thể ghi nhận lần truyền lặp để điều tra vận hành.
- **Trùng khóa nhưng khác nội dung:** đưa vào ngoại lệ xung đột, không chọn ngẫu nhiên và không sửa sự kiện đã lưu.
- **Sự kiện cũ đến muộn:** bản nguồn 1 tới sau bản nguồn 2 không được hạ bản hiện hành. Giữ bằng chứng và quyết định bỏ qua áp dụng hoặc yêu cầu đối chiếu có trách nhiệm.
- **Thiếu đoạn hoặc không có số thứ tự đáng tin:** không tự suy diễn chuỗi đầy đủ. Dùng hợp đồng nguồn để cách ly, đối soát hoặc xin xác nhận; số thứ tự của hai nguồn khác nhau không tạo một thứ tự toàn cục.
- **Hai người cùng thao tác:** lệnh mang `expected_report_version` và `expected_review_version`. Nếu bản thay đổi trước lúc commit, trả lỗi xung đột để người dùng tải lại; không tự chuyển quyết định sang bản mới.
- **Hai lần phát hành đồng thời:** dùng khóa chống lặp gắn hành động, snapshot và phạm vi người nhận. Một lần phát hành được ghi nhận, yêu cầu lặp nhận kết quả cũ hoặc xung đột rõ ràng.

“Đúng một lần” ở đây là tác dụng nghiệp vụ mà hợp đồng hướng tới, không phải lời hứa mạng chỉ truyền một lần. Giao nhận có thể thử nhiều lần; phía nhận cũng cần cơ chế nhận biết cùng thông điệp theo hợp đồng đã thỏa thuận.

## 7. Sản phẩm mẫu: ba phiên bản, hai quyết định quyền

### 7.1. Dữ kiện đầu vào

Cơ sở giả lập `FAC-DEMO-A` có hồ sơ `PAT-DEMO-031`, lượt `ENC-031` và chỉ định `ORD-031`. Báo cáo `RPT-031` chỉ chứa các mã hành chính và tham chiếu giả; `ITEM-A`, `ITEM-B`, `FILE-DEMO` không mang giá trị lâm sàng.

- `NV-LAP` có quyền chuẩn bị và gửi duyệt trong cơ sở A.
- `NV-DUYET` có quyền duyệt nhưng không phải người chuẩn bị gói này.
- `NV-PHATHANH` có quyền phát hành tại thời điểm đầu ngày; quyền thuộc `GRANT-PH@g1`.
- Đích `PORTAL-DEMO-A` nằm trong phạm vi phát hành được phê duyệt. “Xác nhận nhận” chỉ có nghĩa cổng đã nhận thông điệp, không chứng minh một người đã đọc.
- Không có giao dịch thu, chi hoặc quyết định bảo hiểm nào trong dữ kiện. Mọi trạng thái tài chính vẫn độc lập, chưa được xác định từ ca này.

### 7.2. Dòng thời gian chính

| Mốc giả lập | Sự kiện được chấp nhận tại hệ thống đích | Kết quả cần thấy |
| --- | --- | --- |
| 09:00 | Tạo `RPT-031@v1` từ yêu cầu hợp lệ | Dữ liệu `PROCESSING`, chưa xin duyệt, chưa phát hành |
| 09:06 | Chấp nhận sự kiện nguồn xảy ra 09:02, tạo `v2` với bản sơ bộ | `v2` là bản sơ bộ nội bộ; không có lần phát hành |
| 09:08 | `NV-LAP` gửi `SNAP-031-v2` | `v2` sẵn sàng cho duyệt; yêu cầu `REV-031` chờ đúng gói |
| 09:10 | `NV-DUYET` chấp nhận `SNAP-031-v2` | Tạo `APP-031`; được duyệt nhưng chưa phát hành |
| 09:11 | Một tệp thuộc gói được thay theo yêu cầu sửa có thẩm quyền, tạo `v3` | `v3` chưa được duyệt; `APP-031` chỉ còn là quyết định cho `v2` |
| 09:12 | Có lệnh phát hành “bản hiện hành”, mang `expected_version=v2` | Từ chối xung đột phiên bản; không phát hành `v3`, không chuyển duyệt từ `v2` sang `v3` |
| 09:14 | `NV-LAP` gửi `SNAP-031-v3`, sau đó `NV-DUYET` chấp thuận | Tạo quyết định mới `APP-032` cho đúng `v3` |
| 09:15 | Quyền phát hành của `NV-PHATHANH` bị thu hồi, có hiệu lực ngay | Lệnh mới không được phép dựa vào `GRANT-PH@g1` cũ |
| 09:16 | `NV-PHATHANH` bấm phát hành từ màn hình đã mở lúc 09:10 | Từ chối quyền tại thời điểm commit; không có `REL-031` |
| 09:18 | `NV-PHATHANH-2` có phân công hợp lệ phát hành `v3` tới đích đã định | Tạo `REL-031` gắn `v3`, `APP-032`, phạm vi và quyết định quyền mới |
| 09:19 | Lần gửi đầu của `DEL-031` lỗi kênh | `REL-031` vẫn là lần phát hành; giao nhận thất bại, cần thử lại |
| 09:21 | Thử lại cùng thông điệp, đích xác nhận nhận | Cập nhật bằng chứng giao nhận; không tạo báo cáo, lần phát hành hoặc phí mới |

Theo quy tắc ca học tập, khi bản thay đổi trong phạm vi duyệt, nút phát hành bản hiện hành bị chặn cho tới khi bản mới được duyệt. Quyết định `APP-031` không bị xóa hay viết lại thành “chưa từng duyệt”; màn hình chỉ không được dùng nó để tuyên bố `v3` đã được duyệt.

Tại 09:13 có ba phiên bản nội dung nhưng **chưa có lần phát hành thành công nào**. Tại 09:20 có một lần phát hành thành công, một lần gửi thất bại và chưa có xác nhận nhận. Tại 09:22 có một lần phát hành, hai lần gửi và một xác nhận. Không mốc nào trong số đó tự chứng minh người nhận cuối đã đọc hoặc đã thanh toán.

### 7.3. Các nhánh ngoại lệ phải có người nhận trách nhiệm

| Ngoại lệ độc lập với dòng chính | Hệ thống được làm | Phần việc và bằng chứng cần theo dõi |
| --- | --- | --- |
| Sự kiện phiên bản nguồn 1 đến sau khi `v3` được duyệt | Giữ dấu vết, không hạ bản hiện hành | Điều phối tích hợp đối chiếu nguồn; lý do không áp dụng |
| Mã báo cáo đúng nhưng tham chiếu chủ thể khác | Cách ly, không tự gắn sang hồ sơ còn lại | Người có quyền xác minh liên kết; nếu cần gộp hồ sơ phải theo quy trình phê duyệt riêng |
| Người chuẩn bị tự gửi lệnh duyệt | Từ chối theo ma trận phân tách của ca | Lưu sự kiện từ chối; giao cho người duyệt phù hợp |
| Đích yêu cầu lại thông điệp đã nhận | Trả trạng thái hoặc gửi lại theo hợp đồng chống lặp | Liên kết cùng mã phát hành/thông điệp, không cấp thêm quyền |
| Phát hiện lỗi liên kết sau phát hành | Mở yêu cầu sửa/hạn chế có thẩm quyền, giữ lịch sử | Xác định bản và người nhận bị ảnh hưởng; theo dõi thông báo/đính chính tới khi có bằng chứng |
| Thiếu người nhận xử lý việc bị trả lại | Hiển thị hàng đợi không có người phụ trách | Điều phối phân công, hạn xử lý theo chính sách giả lập, nhật ký bàn giao |

Các nhánh là tình huống độc lập, không phải sự kiện đã xảy ra trong dòng chính. Không cộng chúng thành số báo cáo hoặc số lần phát hành của ca chính.

### 7.4. Sản phẩm đầu ra: bảng đọc trạng thái tại mốc cắt

Bảng dưới đây là đầu ra hoàn chỉnh cho các mốc kiểm soát của ca chính. “Chưa có bằng chứng” giới hạn điều hệ thống được phép báo cáo từ dữ kiện đã chấp nhận, không cho phép điền thêm bằng phỏng đoán.

| Mốc cắt | Bản hiện hành và trục dữ liệu | Duyệt dùng được cho bản hiện hành | Phát hành và giao nhận | Người/bộ phận giữ phần việc tiếp theo |
| --- | --- | --- | --- | --- |
| 09:09 | `v2 / READY_FOR_REVIEW` | `REV-031` đang chờ; chưa có quyết định chấp thuận | Chưa phát hành; chưa có lần giao | `NV-DUYET` xử lý yêu cầu duyệt |
| 09:13 | `v3 / PROCESSING` sau thay tệp; chưa gửi duyệt bản này | Không; `APP-031` chỉ bao phủ `v2` | Chưa phát hành; lệnh 09:12 bị từ chối | `NV-LAP` hoàn tất gói và gửi duyệt `v3` |
| 09:17 | `v3 / READY_FOR_REVIEW` | `APP-032` bao phủ `SNAP-031-v3` | Chưa phát hành; lệnh 09:16 bị từ chối quyền | Điều phối phân công người phát hành hợp lệ; không yêu cầu duyệt lại chỉ vì đổi người phát hành |
| 09:20 | `v3 / READY_FOR_REVIEW` | `APP-032` | `REL-031` đã phát hành; `DEL-031` thất bại lần đầu, chưa xác nhận nhận | Bộ phận giao nhận thử lại theo hợp đồng |
| 09:22 | `v3 / READY_FOR_REVIEW` | `APP-032` | Một `REL-031`; hai lần thử gửi; một xác nhận của cổng | Khép việc giao nhận theo mức xác nhận đã cam kết; không tự khép nghĩa vụ “người đọc” nếu chưa có bằng chứng đó |

Ở mốc 09:11, quy tắc của ca đưa bản mới về `PROCESSING` để chuẩn bị gói sửa; đây là trạng thái khởi tạo bản mới, không phải xóa trạng thái lịch sử của `v2`. Sau khi gửi duyệt lúc 09:14, `v3` ở `READY_FOR_REVIEW` ngay cả khi đã duyệt/phát hành, vì hai kết quả ấy nằm ở các trục riêng. Tại cả năm mốc, thu tiền, quyết định bảo hiểm và hoàn tiền đều **chưa xác định từ dữ kiện ca**; không tạo dòng phí từ lệnh bị từ chối hoặc lần retry.

### 7.5. Bộ điều kiện nghiệm thu Given–When–Then

Đây là hợp đồng hành chính của sản phẩm mẫu, không phải kiểm định nội dung chuyên môn. Mỗi lệnh phải trả mã kết quả và tham chiếu truy vết; thông tin chi tiết quyền chỉ được trả trong phạm vi người gọi được phép biết.

| Mã | Given — Đầu vào đã biết | When — Hành động | Then — Kết quả kiểm chứng được |
| --- | --- | --- | --- |
| AC-01 | `SNAP-031-v2` cố định, `REV-031` đang chờ; `NV-DUYET` đúng phân công và khác người lập | Chấp thuận đúng phiên bản yêu cầu | Tạo `APP-031` trỏ `v2` và snapshot; `NOT_RELEASED` giữ nguyên; ghi người, thời điểm và quyết định quyền |
| AC-02 | Hiện hành là `v3` sau thay tệp; lệnh phát hành bản hiện hành mang `expected_version=v2` | Ghi nhận lệnh lúc 09:12 | Từ chối xung đột; không tự chuyển sang `v3`, không tạo `REL` hay giao nhận; giữ `APP-031` trong lịch sử và ghi bản mong đợi/bản thực tế |
| AC-03 | `APP-032` hợp lệ cho `v3`; quyền người gọi đã bị thu hồi trước lệnh mới | Người gọi phát hành lúc 09:16 từ màn hình cũ | Từ chối quyền; không tạo `REL-031`, không thay quyết định duyệt; audit gắn chính sách và quyết định quyền tại thời điểm xử lý |
| AC-04 | `v3` khớp `APP-032`; người thay thế có quyền hiện tại; đúng đích, mục đích và không có chặn | Phát hành lúc 09:18 | Tạo đúng một `REL-031` liên kết `v3`, `APP-032`, phạm vi, tác nhân và bằng chứng quyền; tạo công việc giao nhận tới đích đã duyệt |
| AC-05 | `REL-031` đã có; lần gửi đầu `DEL-031` thất bại; yêu cầu thử lại cùng thông điệp/đích | Đích xác nhận sau lần thử thứ hai | Ghi thêm một lần thử và xác nhận; vẫn một phát hành, không tăng bản báo cáo hay phí; chưa suy ra người nhận đã đọc |
| AC-06 | `SRC-EV-102` đã được tiếp nhận | Cùng khóa xuất hiện lại: nội dung giống hệt hoặc nội dung khác | Giống hệt: trả kết quả tiếp nhận cũ; khác: cách ly xung đột, giao điều phối nguồn; cả hai không tự sửa snapshot đã duyệt |

Với mọi nhánh từ chối, không hiển thị “phát hành thành công” và không đóng phần việc còn mở. Với nhánh tạo công việc giao nhận, nếu chưa đạt mức lưu bền đã cam kết thì trả trạng thái chờ/không thành công rõ ràng, không báo đã giao tới đích.

### 7.6. Vì sao chọn thiết kế này?

1. **Duyệt theo snapshot thay vì mã báo cáo:** Một tệp thay đổi cũng làm đối tượng quyết định khác đi. `APP-031` không bị mất bằng chứng lịch sử, nhưng không thể cấp phép phát hành `v3`.
2. **Quyền tại lúc ghi nhận thay vì lúc mở màn hình:** Khoảng trễ 09:10–09:16 là cửa sổ quyền thay đổi thật; quyết định quyền mới chặn thao tác đã hết thẩm quyền mà không sửa lịch sử duyệt.
3. **Phát hành tách giao nhận:** Lỗi kênh 09:19 là việc của giao nhận, không phải lý do tạo thêm một bản đã duyệt hay thu thêm phí. Mã liên kết cố định giúp đối chiếu hai lần thử về cùng `REL-031`.
4. **Thời gian biết và người nhận trách nhiệm được lưu rõ:** Không dùng sự kiện tới muộn để làm hệ thống “biết trước”. Ngoại lệ có chủ sở hữu và điều kiện đóng việc để không biến chặn phát hành thành một hàng đợi vô chủ.

## 8. Sau phát hành: sửa sai không phải quay lại quá khứ

Nếu `v3` đã phát hành và có yêu cầu sửa, tạo `v4` với tham chiếu bản nguồn, lý do, người yêu cầu và phạm vi ảnh hưởng. Bản mới phải được xử lý theo quy trình tương ứng; không đổi tệp nằm sau đường dẫn của `v3` để làm người nhận tưởng họ đã xem nội dung mới ngay từ đầu.

Cần phân biệt ít nhất ba hành động:

1. **Mở bản sửa:** tạo vòng đời bản mới; không tự động khẳng định bản cũ bị thu hồi hoặc bản mới đã được phát hành.
2. **Hạn chế khả năng cung cấp bản cũ:** một quyết định quyền/phạm vi riêng, có thể có hiệu lực trước khi bản sửa sẵn sàng theo chính sách. Lịch sử vẫn phải tồn tại trong phạm vi truy vết hợp lệ.
3. **Phát hành bản thay thế:** tạo liên kết `supersedes`, xác định người nhận cần thông báo, lưu từng lần gửi và bằng chứng phản hồi. Bản cũ chỉ được đánh dấu đã thay thế theo quyết định đã được ghi nhận, không vì mới tạo một bản nháp.

Không thể bảo đảm một bản đã tải xuống được thu hồi vật lý chỉ bằng việc đổi trạng thái trên cổng. Đặc tả cần thể hiện nghĩa vụ liên hệ/đính chính theo kênh được phép và công việc còn mở. Không coi nút “đã gửi thông báo” là bằng chứng người nhận đã tiếp nhận đúng bản thay thế.

Những hành động này không tự hủy chỉ định, xóa lượt hay xóa nghĩa vụ tài chính. Nếu có yêu cầu hủy dịch vụ hoặc hoàn tiền riêng, cần đối chiếu khối lượng thực tế và quyết định có thẩm quyền qua luồng độc lập. Phê duyệt hoàn tiền cũng khác với bằng chứng tiền đã hoàn.

## 9. Audit, nguồn gốc và trách nhiệm bàn giao

Nguồn gốc trả lời “bản này được tạo từ đâu, bằng hoạt động nào, bởi tác nhân nào”. Nhật ký audit trả lời “ai đã thực hiện hoặc thử thực hiện hành động gì, trên đối tượng nào, kết quả ra sao”. Hai loại bằng chứng liên kết nhau nhưng không thay thế nhau. Cách phân biệt này tương ứng với phạm vi của [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) và [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Một bản ghi chuyển trạng thái có thể cần:

```text
transition_id, event_id, correlation_id
report_id, report_version, snapshot_ref
from_state, to_state, action, outcome, reason
actor_ref, acting_role, organization_scope
permission_decision_ref, policy_version, grant_version
source_event_ref, occurred_at, received_at, recorded_at
review_ref, approval_ref, release_ref, delivery_ref
expected_version, actual_version
next_owner_ref, handoff_reason
```

Không phải mọi trường đều có ở mọi sự kiện; cần hợp đồng dữ liệu cho từng loại hành động. Không sao chép toàn bộ nội dung kết quả vào nhật ký nếu chỉ cần định danh, phiên bản và tham chiếu hạn chế quyền. Tránh ghi token truy cập hoặc đường dẫn công khai nhạy cảm. Quyền xem nhật ký được cấp riêng theo nhiệm vụ.

Với lệnh bị từ chối, trạng thái nghiệp vụ không đổi nhưng nhật ký vẫn cần lý do và bằng chứng kiểm tra. Với thao tác thành công, việc ghi trạng thái và lưu bằng chứng bắt buộc phải có thiết kế nhất quán, tránh phát hành xong nhưng không biết ai đã cho phép. Cách triển khai giao dịch/hàng đợi do thiết kế kỹ thuật quyết định; yêu cầu nghiệp vụ là không báo thành công khi chưa đạt mức ghi nhận đã cam kết.

Phiếu bàn giao ngoại lệ cần nêu đúng báo cáo/phiên bản, loại việc, mức chặn áp dụng, người nhận trách nhiệm và bằng chứng để đóng việc. “Đã báo bộ phận liên quan” mà không có người nhận hoặc trạng thái phản hồi chưa phải bàn giao hoàn tất.

## 10. Liên hệ chuẩn trao đổi mà không đánh đồng ngữ nghĩa

FHIR R4 có tập mã trạng thái báo cáo gồm các khái niệm đăng ký, báo cáo từng phần/sơ bộ, hoàn tất, sửa đổi và các trạng thái khác. Đáng chú ý, định nghĩa `preliminary` có điều kiện ngữ nghĩa riêng, không đơn thuần là “có một ít dữ liệu”; `final` gắn với báo cáo hoàn chỉnh và xác minh của người có thẩm quyền. [HL7 FHIR R4: DiagnosticReportStatus](https://hl7.org/fhir/R4/valueset-diagnostic-report-status.html).

Vì vậy, không ánh xạ máy móc như sau:

| Cách ánh xạ sai | Cách đặc tả rõ hơn |
| --- | --- |
| `PROCESSING` nội bộ luôn bằng `registered` | Xác định ý nghĩa và dữ liệu sẵn có theo hợp đồng; trường hợp không tương đương phải xử lý rõ |
| Tệp vừa đến là `preliminary` | Chỉ gửi mã khi nguồn có thẩm quyền xác nhận đáp ứng ngữ nghĩa trao đổi; nhãn nội bộ không tự chứng minh điều đó |
| `APPROVED` bất kỳ bằng `final` | Kiểm tra quyết định duyệt nào, bao phủ dữ liệu nào, và có phù hợp ngữ nghĩa/hồ sơ triển khai không |
| Có `final` là tất cả người nhận đã được cấp quyền xem | Giữ kiểm soát phát hành, quyền truy cập và giao nhận riêng |
| Bản sửa chỉ là gửi lại bản cũ | Mô tả quan hệ phiên bản và loại thay đổi theo ngữ nghĩa chuẩn áp dụng |

Bảng chuyển trạng thái, quy tắc quyền và mã nội bộ trong bài là đề xuất thiết kế cho tình huống giả lập, không phải quy trình do HL7 bắt buộc. Khi tích hợp thực tế, nhóm dự án cần thống nhất phiên bản chuẩn, hồ sơ triển khai, bên có thẩm quyền gửi từng loại sự kiện và cách xử lý dữ liệu không ánh xạ được.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả vận hành | Cách sửa |
| --- | --- | --- |
| Chỉ có cột `status=done` | Không biết duyệt hay gửi xong, ai còn phải làm gì | Tách các trục trạng thái và đối tượng được mô tả |
| Duyệt theo mã báo cáo không có phiên bản | Nội dung thay đổi nhưng vẫn mang nhãn đã duyệt | Duyệt snapshot cố định và dùng kiểm tra phiên bản khi commit |
| Quản trị viên được tự sửa lịch sử | Không thể tái lập ai đã xem bản nào | Sửa bằng sự kiện/bản mới có quyền, giữ bản và quyết định cũ |
| Chỉ ẩn nút khi hết quyền | Lệnh từ màn hình cũ vẫn chạy được | Kiểm tra quyền phía xử lý tại thời điểm hành động |
| Lấy thời điểm nguồn làm thời điểm hệ thống đã biết | Báo cáo quá khứ dùng bằng chứng chưa nhận được | Tách thời gian nguồn, tiếp nhận, ghi nhận và chấp nhận áp dụng |
| Retry tạo mã nghiệp vụ mới | Tăng báo cáo, lần phát hành hoặc phí giả | Đặc tả khóa chống lặp và kết quả của yêu cầu trùng |
| Xem xác nhận cổng là người đã đọc | Đóng việc thông báo quá sớm | Định nghĩa từng mức xác nhận và nguồn bằng chứng |
| Cho rằng phát hành thành công đồng nghĩa đã thanh toán | Sai đối soát và trách nhiệm các bên | Dùng sự kiện tài chính độc lập; không tự suy ra từ trạng thái kết quả |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với ca `RPT-031`. Chỉ dùng mã hành chính giả; không cộng dồn phiên bản, lần phát hành hoặc chi phí giữa các bài.

### Bài thực hành 1 — Đọc đúng bốn trục

**Đầu vào:** Báo cáo `RPT-041@v1` đã được người có quyền gửi duyệt và chấp thuận snapshot `SNAP-041-v1` lúc 10:00. Lúc 10:02, `REL-041` phát hành đúng bản/đích; lần gửi đầu tới `PORTAL-041` thất bại. Đến mốc cắt 10:03 chưa có lần thử lại, xác nhận nhận, lần xem, hóa đơn hay giao dịch tiền. Không có thay đổi nội dung.

**Đầu ra:** Lập một dòng gồm bốn trục, bản và quyết định duyệt được dùng; nêu phần việc tiếp theo, hai điều không được suy ra từ dữ kiện và số lần phát hành.

### Bài thực hành 2 — Phân loại trùng và đến muộn

**Đầu vào:** Nguồn giả `SRC-052` đã có hợp đồng đánh số phiên bản tăng dần. Hệ thống đã chấp nhận `EV-12`, bản nguồn 12 cho `RPT-052`, nội dung được nhận diện `BODY-A`. Sau đó lần lượt nhận: (a) cùng `SRC-052/EV-12` và `BODY-A`; (b) cùng khóa nhưng `BODY-B`; (c) sự kiện `EV-11`, bản nguồn 11 chưa từng nhận, tới muộn. Bản hiện hành vẫn là bản tạo từ nguồn 12; không có quyết định sửa hay duyệt mới.

**Đầu ra:** Lập ba dòng kết quả tiếp nhận/áp dụng, dữ liệu không được thay đổi, bằng chứng và người nhận ngoại lệ. Phân biệt ghi thêm nhật ký lần truyền với tạo bản nghiệp vụ.

### Bài thực hành 3 — Thu hồi quyền và bản thay thế

**Đầu vào:** `RPT-063@v3` đã phát hành trong `REL-063` tới người nhận `REC-063`. Audit xác nhận người này tải `v3` lúc 11:00 khi quyền còn hợp lệ. Quyền tải mới bị thu hồi lúc 11:05. Lúc 11:06 người đó yêu cầu tải lại; lúc 11:10 một yêu cầu sửa liên kết hành chính tạo `v4` ở dạng nháp, chưa duyệt, chưa phát hành và chưa có quyết định hạn chế/thay thế `v3`. Nhân viên `AUD-063` chỉ có quyền xem nhật ký theo nhiệm vụ, không có quyền mở nội dung tệp.

**Đầu ra:** Viết bốn quyết định: xử lý lần tải mới; giữ lịch sử lần tải cũ; giới hạn của `AUD-063`; phần việc cần mở nếu muốn phát hành bản thay thế và thông báo tới người nhận cũ. Nêu rõ `v3` có tự thành `SUPERSEDED` không và hệ thống có thể cam kết xóa bản đã tải không.

### Bài thực hành 4 — Nghiệm thu đồng thời và bàn giao

**Đầu vào:** Màn hình của `NV-074` giữ `RPT-074@v2`, `APP-074-v2` và quyền `GRANT-074@g1`. Trước khi lệnh phát hành bản hiện hành được ghi nhận, một thay đổi tệp hợp lệ đã tạo `v3` chưa duyệt; quyền phát hành `g1` cũng đã bị thu hồi. Ca độc lập này không có phát hành hoặc giao dịch tiền nào trước đó. `NV-074` vẫn có quyền xem mã báo cáo và trạng thái công việc, nhưng không có quyền phát hành; không có quyền khẩn cấp/bỏ chặn.

**Đầu ra:** Viết ít nhất ba điều kiện Given–When–Then: lệnh cũ; phát hành lại sau khi người khác có quyền tiếp nhận nhưng `v3` chưa duyệt; phát hành sau khi `v3` được duyệt đúng snapshot và mọi chặn được giải quyết. Với mỗi nhánh nêu tác dụng được phép, dữ liệu phải giữ và bằng chứng audit/bàn giao. Không yêu cầu hệ thống tiết lộ mọi lý do kiểm tra cho tài khoản đã mất quyền.

<details>
<summary>Đáp án gợi ý — 4 bài thực hành</summary>

**Bài 1:** Bốn trục là `READY_FOR_REVIEW / APPROVED / RELEASED / FAILED`, đều trỏ đúng `v1`; quyết định duyệt trỏ `SNAP-041-v1`. Có một `REL-041`, một lần gửi thất bại. Bộ phận giao nhận nhận việc thử lại cùng mã theo hợp đồng. Không được suy ra người nhận đã đọc hoặc đã trả tiền: không có xác nhận/tài chính tương ứng. Dữ liệu vẫn ở `READY_FOR_REVIEW` sau duyệt vì “đã duyệt” thuộc trục riêng, không phải tiến độ truyền.

**Bài 2:**

| Lần | Kết quả và dữ liệu giữ nguyên | Bằng chứng/phần việc |
| --- | --- | --- |
| a | Trùng hợp lệ; trả kết quả tiếp nhận `EV-12` đã có, không tạo phiên bản | Ghi lần truyền lặp nếu cần theo chính sách; không mở việc sửa dữ liệu |
| b | Xung đột cùng khóa; cách ly `BODY-B`, không ghi đè `BODY-A` hay bản hiện hành | Giữ bằng chứng hai lần nhận và tham chiếu nội dung được bảo vệ; giao điều phối tích hợp xác minh nguồn |
| c | Nhận sự kiện cũ để truy vết nhưng không áp dụng hạ bản nguồn 12 xuống 11 | Ghi bản nguồn/thời điểm nhận/lý do không áp dụng; điều phối nguồn đối soát nếu hợp đồng yêu cầu |

Sự kiện mới được nhận không đồng nghĩa với phiên bản nghiệp vụ mới được chấp nhận. Khóa giống nhau mà nội dung khác là xung đột, không phải một lệnh sửa có thẩm quyền.

**Bài 3:** (1) Từ chối tải mới lúc 11:06 theo quyền hiện tại, không dùng lần cho phép 11:00 làm quyền vĩnh viễn; lưu quyết định quyền và audit. (2) Giữ bằng chứng tải 11:00 là hợp lệ tại thời điểm đó, không xóa ngược lịch sử. (3) `AUD-063` xem thông tin nhật ký trong nhiệm vụ được giao, không nhờ quyền audit để mở tệp. (4) Giao người phụ trách hoàn thiện/duyệt `v4`, người có quyền quyết định phạm vi cung cấp, phát hành liên kết thay thế và theo dõi thông báo tới từng đích bị ảnh hưởng bằng kênh được phép. `v3` không tự thành `SUPERSEDED` vì có nháp `v4`; muốn hạn chế cung cấp phải có quyết định riêng. Không cam kết xóa bản đã tải: quyền truy cập mới và vật phẩm đã nằm ngoài cổng là hai vấn đề khác nhau.

**Bài 4:**

| Given | When | Then |
| --- | --- | --- |
| Hiện hành `v3` chưa duyệt và quyền người gọi đã thu hồi | Lệnh cũ mang `v2/g1` được xử lý | Không phát hành, không giao nhận hay tạo phí; giữ `APP-074-v2` trong lịch sử. Trả lỗi theo chính sách an toàn, audit lý do thực sự đã đánh giá, tham chiếu phiên bản và quyết định quyền; không cần công khai toàn bộ kiểm tra |
| Người thay thế có quyền hiện tại nhưng `v3` vẫn chưa duyệt | Yêu cầu phát hành `v3` | Chặn do thiếu duyệt đúng snapshot; giao người chuẩn bị/người duyệt xử lý, không tái sử dụng `APP-074-v2` |
| `v3` đã có quyết định duyệt đúng gói; người phát hành có quyền, đúng phạm vi và không có chặn | Lệnh mới mang phiên bản mong đợi khớp tại lúc ghi nhận | Tạo một lần phát hành liên kết `v3` và quyết định duyệt/quyền mới; lưu công việc giao nhận, người nhận trách nhiệm và audit nhất quán |

Thứ tự kiểm tra và mã lỗi công khai thuộc hợp đồng của hệ thống; điều bắt buộc là không có tác dụng bị cấm khi một điều kiện cần chưa đạt. Không “sửa hộ” lệnh cũ sang bản mới; người có quyền phải xác nhận lại đối tượng quyết định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã duyệt” không trả lời được “đích đã nhận đúng bản chưa”?
2. Mã băm snapshot có tự chứng minh người gửi có quyền hoặc nội dung đúng không? Nó giúp kiểm chứng điều gì?
3. Khi tệp thuộc snapshot được thay, quyết định duyệt cũ có phải bị xóa không? Quyết định đó có bao phủ bản mới không?
4. Vì sao chỉ lưu `occurred_at` không đủ để tái lập điều hệ thống đã biết tại một mốc quá khứ?
5. Có mã trao đổi FHIR `final` thì có thể bỏ kiểm tra quyền phát hành/tải mới không? Vì sao?
6. Mở bản sửa hoặc có xác nhận nhận bản thay thế có tự chứng minh một khoản hoàn tiền đã được chi không?

<details>
<summary>Đáp án gợi ý — 6 câu hỏi tự kiểm tra</summary>

1. Duyệt là quyết định trên snapshot; giao nhận là bằng chứng cho từng đích/thông điệp. Kênh gửi có thể thất bại sau phát hành, nên phải đọc đúng trục và mã liên kết.
2. Không. Mã băm hỗ trợ phát hiện gói khác với gói đối chiếu, nhưng không thay nhận diện nguồn, quyết định quyền hay xác nhận của người có thẩm quyền.
3. Giữ quyết định cũ gắn bản cũ để truy vết; nó không tự bao phủ bản mới. Thay đổi thuộc phạm vi duyệt cần bản/snapshot và quyết định tương ứng.
4. Sự kiện có thể tới muộn hoặc bị cách ly. Phải có thời điểm tiếp nhận, ghi nhận/chấp nhận áp dụng và mốc cắt để không sử dụng bằng chứng hệ thống chưa biết.
5. Không. Mã mô tả ngữ nghĩa trạng thái báo cáo theo hợp đồng trao đổi; không tự cấp quyền cho mọi người nhận hay chứng minh việc giao nhận. Quyền phải được xét đúng hành động và thời điểm.
6. Không. Bản sửa, xác nhận giao nhận, phê duyệt hoàn và bằng chứng tiền đã chi là các đối tượng/sự kiện riêng. Phải đối chiếu luồng tài chính có thẩm quyền trước khi kết luận.

</details>

## Checklist trước khi xuất bản

- [ ] Định danh riêng chủ thể, lượt, chỉ định, báo cáo, phiên bản, phát hành và giao nhận; không dùng một mã thay mọi đối tượng.
- [ ] Mỗi nhãn trạng thái nêu rõ trục, phiên bản/đích mà nó mô tả; không có nhãn “xong” mơ hồ.
- [ ] Snapshot duyệt đóng băng phiên bản thành phần, tệp và tham chiếu; thay đổi thuộc phạm vi tạo bản mới.
- [ ] Quyết định duyệt cũ vẫn truy vết được nhưng không được áp sang bản mới.
- [ ] Lệnh phát hành kiểm tra phiên bản mong đợi, quyền hiện tại, mục đích, phạm vi, chặn và phân tách nhiệm vụ.
- [ ] Sự kiện trùng giống nội dung, cùng khóa khác nội dung và bản cũ tới muộn có ba kết quả áp dụng được đặc tả riêng.
- [ ] Có thời điểm nguồn, tiếp nhận, ghi nhận/chấp nhận áp dụng để tái lập mốc hệ thống đã biết.
- [ ] Thử lại giữ nguyên tác dụng nghiệp vụ; phân biệt số bản, lần phát hành, lần thử gửi và xác nhận.
- [ ] Luồng sửa/hạn chế/thay thế giữ lịch sử và theo dõi người nhận bị ảnh hưởng; không hứa thu hồi vật lý bản đã tải.
- [ ] Mọi ngoại lệ có người nhận trách nhiệm, phạm vi chặn và bằng chứng đủ để đóng phần việc.
- [ ] Nhật ký ghi đúng bản, tác nhân, quyết định quyền và kết quả, không chứa token hoặc bản sao nội dung không cần thiết.
- [ ] Không suy ra phí, thu/hoàn tiền hoặc quyết định bảo hiểm từ trạng thái kết quả; mọi ví dụ chỉ hành chính giả lập.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng để đối chiếu khái niệm dữ liệu và ngữ nghĩa mã. Nội dung mô hình, vai trò, quy tắc quyền và ca giả lập là thiết kế học tập của bài, không phải trích quy trình bắt buộc từ nguồn.

- [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): ranh giới báo cáo và các tham chiếu liên quan.
- [HL7 FHIR R4 — DiagnosticReportStatus](https://hl7.org/fhir/R4/valueset-diagnostic-report-status.html): ngữ nghĩa tập mã trạng thái báo cáo.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn gốc và tác nhân tạo/thay đổi một phiên bản dữ liệu.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): nhật ký sự kiện phục vụ truy vết và kiểm soát an toàn thông tin.
