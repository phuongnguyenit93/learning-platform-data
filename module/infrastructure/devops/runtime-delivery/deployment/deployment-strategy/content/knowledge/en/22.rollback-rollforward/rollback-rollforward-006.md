# Chọn roll-forward khi quay lui không còn an toàn hoặc khả thi

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, rollback thường là phương án đầu tiên được cân nhắc khi một bản phát hành gây lỗi: đưa traffic về phiên bản ổn định trước đó hoặc khôi phục artifact cũ. Tuy nhiên, rollback chỉ an toàn khi phiên bản cũ còn tương thích với trạng thái hệ thống hiện tại. Sau khi migration dữ liệu, thay đổi định dạng message, ghi dữ liệu mới hoặc tạo side effect bên ngoài, quay lại binary cũ có thể làm mất dữ liệu, đọc sai trạng thái hoặc khiến lỗi nghiêm trọng hơn.

Khi trạng thái hệ thống đã tiến xa đến mức phiên bản cũ không thể xử lý an toàn, nhóm cần chọn **roll-forward**: giữ hệ thống ở trạng thái hiện tại, sửa lỗi bằng cấu hình, feature flag, hotfix hoặc phiên bản mới hơn rồi triển khai tiếp theo một lộ trình có kiểm soát. Roll-forward không có nghĩa là bỏ qua rollback; đó là quyết định dựa trên tính tương thích và khả năng phục hồi của dữ liệu, ứng dụng và dependency.

Bài học này giúp người học nhận biết khi nào rollback không còn an toàn hoặc khả thi, lựa chọn biện pháp containment trước khi sửa, thiết kế bản sửa tiến về phía trước, xử lý migration và side effect không đảo ngược, rồi xác minh kết quả qua health check, telemetry và guardrail trên Kubernetes hoặc cloud.

## 1. Phân biệt rollback và roll-forward

**Rollback** đưa một thành phần về phiên bản hoặc trạng thái trước đó. Ví dụ: chuyển traffic từ `v2` về `v1`, khôi phục image cũ hoặc chuyển Blue-Green route về môi trường Blue.

**Roll-forward** sửa trạng thái hiện tại bằng thay đổi mới hơn. Ví dụ: phát hành `v2.0.1` sửa lỗi trong `v2`, chạy migration bổ sung để sửa dữ liệu, thay cấu hình hoặc tắt một hành vi lỗi bằng feature flag.

| Tiêu chí | Rollback | Roll-forward |
|---|---|---|
| Hướng thay đổi | Quay về artifact/trạng thái trước | Tiến lên bằng cấu hình, code hoặc migration mới |
| Điều kiện chính | Phiên bản cũ đọc/ghi được trạng thái hiện tại và side effect có thể xử lý | Có thể sửa lỗi mà không phá dữ liệu/trạng thái đang tồn tại |
| Thời gian | Có thể nhanh nếu chỉ đổi traffic/image và tương thích | Cần xây dựng, kiểm thử và phát hành thay đổi mới; có thể giảm thời gian ảnh hưởng bằng containment |
| Rủi ro dữ liệu | Có thể mất hoặc đọc sai dữ liệu mới nếu schema/semantics đã thay đổi | Có thể giữ nguyên trạng thái hiện tại nhưng cần migration/repair đúng cách |
| Ví dụ | Chuyển traffic về `v1` khi schema vẫn tương thích | Phát hành `v2.0.1` sửa parser cho giá trị mới đã được ghi |

Không có quy tắc “rollback luôn an toàn hơn”. Lựa chọn đúng phụ thuộc vào trạng thái thực tế sau khi phát hành, không chỉ vào việc image cũ còn tồn tại hay không.

## 2. Điều kiện quyết định rollback còn an toàn hay không

Trước khi đổi version hoặc route, đánh giá ít nhất năm lớp tương thích:

1. **Application compatibility:** binary cũ có đọc được config, state, session và protocol mà phiên bản mới đang sử dụng không?
2. **Database compatibility:** schema và dữ liệu hiện tại có nằm trong tập giá trị mà code cũ hiểu được không?
3. **Message/event compatibility:** consumer cũ có hiểu message mới, event version mới hoặc offset/partition state hiện tại không?
4. **External side effects:** thanh toán, email, shipment, webhook hoặc thao tác với đối tác đã xảy ra có thể hoàn tác hoặc bù trừ không?
5. **Operational recoverability:** backup, replication, key, secret, route và capacity có cho phép khôi phục trong RTO/RPO không?

Nếu một lớp không tương thích, rollback có thể làm sự cố nặng hơn. Cần ghi rõ bằng chứng thay vì dựa trên giả định như “chỉ cần đổi image tag là xong”.

### 2.1. Ma trận tín hiệu

| Tín hiệu sau phát hành | Rủi ro khi rollback | Hướng xử lý ban đầu |
|---|---|---|
| Schema chỉ thêm field nullable, code cũ bỏ qua field mới | Thường thấp nếu reader/writer đã kiểm chứng | Rollback có thể khả thi; xác minh dữ liệu và migration |
| Đã drop/rename cột hoặc đổi kiểu không tương thích | Code cũ có thể lỗi query hoặc deserialize | Ưu tiên migration forward hoặc compatibility layer |
| Phiên bản mới đã ghi enum/status mà code cũ không hiểu | Code cũ có thể từ chối hoặc diễn giải sai bản ghi | Giữ binary tương thích hoặc roll-forward reader/fix |
| Đã chuyển đổi dữ liệu theo phép biến đổi lossy | Không thể khôi phục giá trị ban đầu chỉ bằng đổi binary | Roll-forward hoặc phục hồi dữ liệu có kiểm soát từ nguồn tin cậy |
| Event/message mới đã được publish và consumer cũ không hiểu | Consumer cũ có thể poison message hoặc xử lý sai | Nâng consumer, chuyển đổi message hoặc phát hành schema-compatible fix |
| Đã thực hiện thanh toán/gửi hàng/gửi email | Không thể xóa side effect bằng rollback ứng dụng | Đối soát và compensation theo nghiệp vụ; roll-forward |
| Signing key cũ đã bị thu hồi/xóa | Phiên bản cũ có thể không xác minh token còn hiệu lực | Khôi phục verifier/key theo quy trình an toàn hoặc roll-forward |
| Backup không đủ mới hoặc restore vượt RTO | Khôi phục có thể mất giao dịch hoặc kéo dài outage | Không restore mù quáng; ưu tiên sửa tiến về phía trước |
| Hai database đã nhận ghi độc lập | Không rõ nguồn nào là dữ liệu chuẩn | Dừng ghi có kiểm soát, đối chiếu và xử lý conflict trước quyết định |

Các trường hợp trong bảng là dấu hiệu cần điều tra, không phải lệnh tự động. Ví dụ, thêm field nullable chỉ tương thích khi ứng dụng cũ thực sự bỏ qua field đó và không có constraint, trigger hoặc query mới làm thay đổi semantics.

## 3. Những tình huống rollback có thể gây mất an toàn

### 3.1. Database migration đã thay đổi schema hoặc semantics

Binary cũ có thể phụ thuộc vào tên cột, kiểu dữ liệu, constraint, index hoặc stored procedure trước migration. Nếu phiên bản mới đã xóa cột cũ, đổi kiểu dữ liệu hoặc ghi theo semantics mới, rollback binary không tự khôi phục database.

Ví dụ:

- `v1` đọc `orders.total_amount` theo đơn vị tiền tệ chính.
- `v2` đổi sang `amount_minor_units` và bắt đầu ghi giá trị theo đơn vị nhỏ nhất.
- Sau khi `v2` đã ghi dữ liệu, `v1` vẫn đọc `total_amount` cũ hoặc hiểu sai đơn vị.

Đổi image về `v1` có thể khiến số tiền bị đọc sai. Cần giữ ứng dụng tương thích, tạo migration forward để đồng bộ/chuẩn hóa dữ liệu hoặc có adapter đọc đúng định dạng mới.

### 3.2. Dữ liệu đã được biến đổi không thể đảo ngược

Một migration có thể gộp hai trường, làm tròn số, chuẩn hóa dữ liệu hoặc loại bỏ thông tin cũ. Nếu phép biến đổi mất thông tin, reverse migration không thể tái tạo giá trị ban đầu một cách chắc chắn.

Trước khi chạy migration có nguy cơ lossy, cần:

- Xác định field nào bị mất hoặc thay đổi ý nghĩa.
- Lưu snapshot/backup và xác minh khả năng restore.
- Lưu mapping hoặc dữ liệu nguồn cần thiết cho phục hồi.
- Thử migration và reverse/forward recovery trên bản sao dữ liệu đại diện.
- Định nghĩa rõ thời điểm không còn hỗ trợ rollback về schema cũ.

Nếu dữ liệu đã thay đổi và không còn nguồn khôi phục đáng tin cậy, roll-forward bằng migration sửa sai thường an toàn hơn việc chạy reverse migration suy đoán.

### 3.3. Side effect bên ngoài đã xảy ra

Rollback code không thể tự thu hồi một khoản thanh toán đã capture, một email đã gửi, một shipment đã rời kho hoặc một webhook đã được đối tác xử lý. Nếu phiên bản cũ chạy lại và gửi cùng yêu cầu lần nữa, có thể tạo side effect trùng.

Hãy dùng operation ID/idempotency key, tra cứu trạng thái đối tác và quy trình compensation. Compensation là hành động nghiệp vụ bù trừ, không phải lúc nào cũng là đảo ngược chính xác. Ví dụ hoàn tiền khác với việc xóa giao dịch thanh toán đã capture.

### 3.4. Message queue và event đã tiến về schema mới

Producer mới có thể đã gửi message chứa field, enum hoặc event type mới. Consumer cũ khi rollback có thể không deserialize được, đưa message vào dead-letter hoặc diễn giải sai trạng thái. Cũng cần xem xét offset đã commit và event đã xử lý; quay consumer về bản cũ không làm các event đã commit quay lại queue.

Nếu producer đã phát message mới, có thể cần tiếp tục dùng consumer tương thích, chạy adapter chuyển schema hoặc phát hành consumer fix. Không reset offset toàn bộ chỉ để “chạy lại từ đầu” nếu chưa đánh giá side effect và idempotency.

### 3.5. Key, token, session và protocol đã thay đổi

Nếu phiên bản mới phát hành token bằng key mới, đổi cookie/session format hoặc thay protocol, phiên bản cũ có thể không đọc được session đang hoạt động. Nếu key cũ đã bị thu hồi hoặc xóa, rollback binary cũng không khôi phục khả năng xác minh token.

Ưu tiên khôi phục khả năng đọc/verify theo quy trình quản lý key, giữ overlap key khi còn token hợp lệ và phát hành bản sửa tương thích. Không hạ thấp xác thực chữ ký hoặc authorization để làm phiên bản cũ chấp nhận dữ liệu mới.

## 4. Roll-forward không có nghĩa là tiếp tục mở rộng traffic ngay

Khi xác định rollback không an toàn, hành động đầu tiên vẫn là giới hạn ảnh hưởng. Roll-forward là hướng sửa trạng thái; trước khi có bản sửa, có thể cần:

- Dừng rollout và giữ nguyên tỷ lệ traffic hiện tại.
- Tắt feature flag hoặc kill switch nếu hành vi lỗi có thể tách khỏi phần code cần giữ.
- Giảm Canary weight hoặc giới hạn theo region/cohort nếu route về phiên bản cũ không an toàn.
- Tạm dừng một loại request/job gây lỗi trong khi bảo toàn dữ liệu đã ghi.
- Chuyển một số luồng sang read-only hoặc degraded mode theo runbook.
- Chặn producer phát message mới theo schema không tương thích, nếu làm vậy không gây mất nghiệp vụ.
- Bảo toàn log, trace, artifact digest, migration version, offset và snapshot để điều tra.

Containment cần chọn theo dependency. Nếu `v1` không đọc được schema do `v2` tạo, giảm traffic về `v1` có thể gây lỗi; giữ `v2` ở phạm vi nhỏ và tắt tính năng lỗi có thể an toàn hơn. Không thực hiện chuyển route chỉ vì rollback là nút có sẵn trong pipeline.

## 5. Quy trình ra quyết định: rollback hay roll-forward

Thực hiện theo thứ tự sau:

1. **Xác nhận sự cố:** xác định version, artifact digest, thời điểm bắt đầu, region, route và chỉ số bị ảnh hưởng.
2. **Giới hạn blast radius:** dừng promote, giữ traffic, giảm exposure hoặc tắt feature có thể tách biệt an toàn.
3. **Đóng băng thay đổi trạng thái:** tạm dừng migration/producer/job có thể làm dữ liệu tiến xa hơn trong khi điều tra, nếu việc dừng không tạo rủi ro mới.
4. **Kiểm tra tương thích rollback:** schema, dữ liệu, message, session/token, key, external side effect, backup và reverse replication.
5. **Đánh giá RTO/RPO:** so sánh thời gian và mức mất dữ liệu của restore/rollback với phương án sửa tiến về phía trước.
6. **Chọn hướng:** rollback khi mọi điều kiện tương thích và phục hồi được chứng minh; roll-forward khi quay lại có thể làm mất dữ liệu hoặc tạo lỗi mới.
7. **Phê duyệt và thực thi:** dùng runbook, người chịu trách nhiệm, checkpoint và giới hạn traffic rõ ràng.
8. **Xác minh:** kiểm tra health, error rate, latency, dữ liệu, queue, side effect và chỉ số nghiệp vụ.
9. **Kết thúc:** ghi lại quyết định, nguyên nhân, dữ liệu đã sửa, rủi ro còn lại và hành động phòng ngừa.

```mermaid
flowchart TD
    A[Phát hiện release gây lỗi] --> B[Stop promote / giới hạn blast radius]
    B --> C[Kiểm tra schema, data, message, key, side effect]
    C --> D{Phiên bản cũ đọc/ghi an toàn trạng thái hiện tại?}
    D -->|Có, đã kiểm chứng| E{Restore/rollback đáp ứng RTO/RPO?}
    E -->|Có| F[Rollback theo runbook]
    E -->|Không| G[Chọn roll-forward / recovery]
    D -->|Không hoặc chưa rõ| G
    G --> H[Containment: flag, traffic cap, pause job]
    H --> I[Hotfix / config fix / migration forward / compensation]
    I --> J[Canary bản sửa và kiểm tra guardrail]
    F --> K[Verify dữ liệu và nghiệp vụ]
    J --> K
    K --> L{Ổn định và đúng dữ liệu?}
    L -->|Có| M[Tiếp tục mở rộng và đóng incident]
    L -->|Không| N[Giữ giới hạn, điều tra và sửa tiếp]
```

Nếu không thể xác minh khả năng tương thích rollback trong thời gian incident, coi rollback là chưa an toàn. Không suy đoán rằng “chưa thấy lỗi” đồng nghĩa dữ liệu tương thích.

## 6. Bảng quyết định nhanh

| Câu hỏi | Nếu Có | Nếu Không hoặc Chưa rõ |
|---|---|---|
| Binary cũ có đọc được schema và giá trị dữ liệu mới? | Tiếp tục đánh giá rollback | Ưu tiên roll-forward/adapter |
| Reverse migration có bảo toàn dữ liệu? | Có thể xem xét rollback DB theo kế hoạch | Không chạy reverse migration mù quáng |
| Message/session/token mới được phiên bản cũ hiểu và xác minh? | Tiếp tục đánh giá | Giữ consumer/reader tương thích và roll-forward |
| Side effect đã xảy ra có thể bù trừ an toàn? | Thực hiện compensation theo nghiệp vụ | Đối soát và xử lý tiến về phía trước |
| Backup/recovery đáp ứng RTO/RPO và không mất write cần giữ? | Có thể chọn restore theo runbook | Ưu tiên sửa hiện trạng hoặc recovery có chọn lọc |
| Phạm vi lỗi có thể cô lập bằng feature flag/traffic? | Dùng containment để giảm tác động | Đánh giá dừng service hoặc chế độ an toàn rộng hơn |

Chỉ chọn rollback khi các điều kiện cần thiết đều được kiểm chứng. Một câu trả lời “chưa rõ” ở schema, dữ liệu hoặc side effect là lý do để tạm dừng thao tác quay lui cho đến khi có bằng chứng.

## 7. Các chiến thuật roll-forward

### 7.1. Configuration fix

Nếu nguyên nhân là cấu hình sai và cấu hình mới có thể được áp dụng mà không đổi schema/protocol, sửa config có thể là cách nhanh nhất. Cần version hóa config, kiểm tra diff, giới hạn phạm vi và có cách khôi phục config trước nếu bản sửa gây lỗi khác.

Không sửa trực tiếp cấu hình production ngoài hệ thống quản lý nếu thay đổi không được ghi nhận. Cấu hình không truy vết sẽ khiến các instance/region chạy khác nhau và khó tái hiện sự cố.

### 7.2. Feature flag hoặc kill switch

Nếu lỗi nằm trong một hành vi có flag, tắt flag có thể giảm tác động trong khi vẫn giữ binary mới tương thích với dữ liệu đã ghi. Trước khi tắt, xác minh flag thực sự kiểm soát đường code lỗi và việc tắt không làm mất khả năng đọc dữ liệu mới.

Feature flag không thay thế authorization và không đảo ngược side effect đã xảy ra. Nếu flag chỉ ngăn tạo thêm giao dịch mới, vẫn cần đối soát các giao dịch đã tạo.

### 7.3. Hotfix hoặc patch release

Tạo phiên bản mới hơn như `v2.0.1` sửa nguyên nhân trực tiếp, giữ tương thích với schema và dữ liệu hiện tại. Hotfix nên nhỏ, có test tái hiện lỗi, kiểm tra regression và được phát hành qua phạm vi canary nhỏ trước khi mở rộng.

Không gộp nhiều refactor hoặc thay đổi không liên quan vào hotfix incident nếu chúng làm tăng phạm vi kiểm thử và khó xác định tác động.

### 7.4. Forward database migration

Khi schema mới đã được dùng hoặc migration cũ không thể đảo ngược, tạo migration bổ sung để đưa dữ liệu về trạng thái hợp lệ. Migration phải idempotent hoặc có checkpoint, giới hạn batch, ghi nhận số row đã sửa và có bước verify.

Nếu dữ liệu đã bị chuyển đổi sai, xác định nguồn chuẩn trước khi sửa. Có thể cần replay từ event log, snapshot hoặc backup theo một mốc; không suy ra dữ liệu gốc từ giá trị đã mất thông tin.

### 7.5. Compensation và reconciliation

Với side effect ngoài, dùng quy trình compensation phù hợp nghiệp vụ: refund, cancel shipment, gửi thông báo điều chỉnh hoặc tạo giao dịch bù. Sau đó chạy reconciliation để đối chiếu trạng thái nội bộ với đối tác.

Compensation có thể thất bại hoặc cần con người xử lý. Phải có operation ID, trạng thái từng bước, retry idempotent và dead-letter/manual review cho trường hợp không tự phục hồi được.

## 8. Roll-forward với database và migration

### 8.1. Ưu tiên Expand-Migrate-Contract

Một migration tương thích giúp ứng dụng cũ và mới cùng tồn tại:

1. **Expand:** thêm cột/bảng/field mới mà code cũ có thể bỏ qua; giữ cấu trúc cũ.
2. **Deploy compatible readers:** triển khai code mới đọc cả format cũ và mới, nhưng chưa ghi format mới nếu consumer cũ chưa hỗ trợ.
3. **Migrate:** backfill dữ liệu theo batch, có checkpoint, đối chiếu count/checksum và theo dõi lag.
4. **Switch writers:** chuyển writer khi mọi reader cần thiết đã hiểu định dạng mới.
5. **Observe:** giữ tương thích trong cửa sổ rollback và theo dõi lỗi/consistency.
6. **Contract:** chỉ xóa cấu trúc cũ khi hết cửa sổ rollback và không còn binary/consumer cần nó.

Nếu đã ở giai đoạn Contract và đã xóa cột cũ, rollback về binary cũ có thể không còn khả thi. Khi đó cần phát hành forward fix hoặc adapter, không tự tạo lại cột rỗng rồi coi như dữ liệu đã phục hồi.

### 8.2. Giữ writer authority rõ ràng

Trong migration, chỉ định database hoặc service nào là nguồn ghi chuẩn. Nếu hai nơi đã nhận write độc lập, trước khi sửa cần:

- Tạm dừng hoặc giới hạn write theo runbook nếu có thể.
- Thu thập watermark, transaction ID, event offset và version.
- Đối chiếu bản ghi khác nhau theo quy tắc nghiệp vụ.
- Xác định dữ liệu nào đã được client xác nhận và không được làm mất.
- Ghi nhận conflict và quyết định xử lý.

Không dùng last-write-wins theo timestamp cho dữ liệu tài chính hoặc trạng thái nghiệp vụ nếu đồng hồ có thể lệch hoặc thay đổi không có tính giao hoán.

## 9. Chọn chiến lược triển khai bản sửa

Roll-forward vẫn cần chọn cách phát hành phù hợp với downtime, tài nguyên và blast radius.

| Chiến lược | Cách áp dụng bản sửa | Khi phù hợp | Điều cần chú ý |
|---|---|---|---|
| Recreate | Dừng phiên bản hiện tại rồi chạy bản sửa | Có cửa sổ downtime hoặc không thể chạy song song | Tránh mất request; xác minh trạng thái dữ liệu trước khi khởi động lại |
| Rolling Update | Thay Pod/instance theo batch | Có thể chạy mixed-version và schema tương thích | Health/readiness phải tốt; bản cũ không được xử lý sai dữ liệu mới |
| Blue-Green | Chuẩn bị môi trường mới rồi chuyển traffic | Có tài nguyên cho hai môi trường và route cutover rõ | Green phải dùng được trạng thái dữ liệu hiện tại; giữ môi trường cũ không đồng nghĩa có thể quay về an toàn |
| Canary | Gửi một phần traffic đến bản sửa rồi tăng dần | Có metric theo version và khả năng giới hạn traffic | Đủ sample, freshness, labels và guardrail trước khi promote |

Nếu rollback không an toàn do dữ liệu mới, Blue-Green không tự giải quyết vấn đề: Blue có thể vẫn không hiểu dữ liệu do Green đã ghi. Tương tự, Rolling Update cần backward/forward compatibility; Canary chỉ giảm blast radius chứ không làm side effect biến mất.

## 10. Kiểm thử và guardrail cho bản sửa tiến về phía trước

Trước khi phát hành bản sửa:

- Tạo test tái hiện lỗi trên dữ liệu có cùng schema/version với production.
- Kiểm thử cả reader cũ và mới nếu còn mixed-version instance.
- Kiểm thử migration/repair trên bản sao dữ liệu đại diện và đo thời gian chạy.
- Xác minh idempotency khi job hoặc compensation được retry.
- Kiểm tra message/event cũ và mới, consumer lag và dead-letter.
- Kiểm tra backup, snapshot và khả năng khôi phục trước khi chạy thao tác dữ liệu rủi ro.
- Định nghĩa hard guardrail: data corruption, payment error, authorization failure, 5xx, latency và saturation.
- Chuẩn bị feature flag, traffic cap và runbook dừng/tiếp tục.

Trong Canary bản sửa, so sánh với baseline theo cùng region/route/time window. Kiểm tra dữ liệu telemetry đủ mới, có label version và đủ mẫu; nhưng không trì hoãn rollback/containment khi có hard safety failure.

## 11. Ví dụ thực hành: rollback không an toàn sau khi schema đã tiến lên

Giả sử `checkout-api:v2` đã triển khai ở 20% traffic. Migration thêm `payment_state_v2`; phiên bản mới đã ghi các trạng thái `AUTH_PENDING` và `CAPTURE_RECONCILED`. `v1` chỉ hiểu `PENDING`, `PAID` và `FAILED`. Sau phát hành, một lỗi khiến một số request trả 500.

**Bước 1 — Containment.** Dừng tăng Canary, giữ exposure ở mức hiện tại hoặc giảm theo đánh giá rủi ro. Tắt feature flag của nhánh code gây 500 nếu việc tắt không làm mất khả năng xử lý trạng thái mới. Ghi lại image digest, migration version, số bản ghi theo trạng thái và trace lỗi.

**Bước 2 — Đánh giá rollback.** Kiểm tra `v1` đọc `payment_state_v2` hay không. Vì `v1` không hiểu `AUTH_PENDING` và `CAPTURE_RECONCILED`, chuyển toàn bộ traffic về `v1` có thể làm giao dịch bị hiểu sai hoặc không thể tiếp tục. Không rollback binary chỉ vì `v1` từng ổn định trước đó.

**Bước 3 — Chọn roll-forward.** Giữ phiên bản có khả năng đọc schema mới và tạo hotfix `v2.0.1` sửa nhánh gây 500. Nếu cần, bổ sung logic xử lý trạng thái mới theo state machine; không đổi các trạng thái đã ghi thành giá trị cũ nếu phép chuyển đổi làm mất thông tin thanh toán.

**Bước 4 — Kiểm thử.** Dùng dữ liệu staging có đủ ba trạng thái, xác minh `v2.0.1` đọc và xử lý đúng, test retry/idempotency và đối chiếu với payment provider. Kiểm tra cả request mới và giao dịch đang ở trạng thái pending.

**Bước 5 — Canary bản sửa.** Đưa `v2.0.1` vào một cohort nhỏ, theo dõi 5xx, payment reconciliation, duplicate charge, p95/p99 và queue lag. Tăng traffic từng bước khi guardrail đạt.

**Bước 6 — Hoàn tất.** Mở rộng bản sửa, đối soát các giao dịch đã bị ảnh hưởng và ghi nhận quyết định không rollback cùng bằng chứng tương thích. Chỉ xem xét loại bỏ hỗ trợ trạng thái cũ sau khi hết cửa sổ rollback và toàn bộ consumer đã được cập nhật.

Nếu xuất hiện giao dịch đã capture nhưng ứng dụng không ghi nhận, không gửi capture lần nữa một cách mù quáng. Tra cứu provider theo idempotency/operation ID rồi cập nhật trạng thái nội bộ hoặc thực hiện compensation theo quy trình thanh toán.

## 12. Runbook khi chọn roll-forward

Một runbook có thể dùng cấu trúc sau:

| Giai đoạn | Hành động | Bằng chứng hoàn tất |
|---|---|---|
| Detect | Xác định version, artifact, phạm vi và lỗi | Incident timeline, dashboard, trace |
| Contain | Dừng promote, giới hạn traffic, tắt hành vi lỗi nếu an toàn | Traffic weight, flag state, health signal |
| Preserve | Lưu log, event offset, migration version, snapshot và dữ liệu đối soát | Snapshot ID, watermark, artifact digest |
| Decide | Đánh giá rollback compatibility và RTO/RPO | Quyết định kèm lý do/evidence |
| Fix forward | Config fix, hotfix, migration, adapter hoặc compensation | Change ID, test report, migration result |
| Validate | Canary và kiểm tra dữ liệu/nghiệp vụ | Guardrail, reconciliation, error/latency |
| Expand | Mở rộng theo region/batch/cohort | Checkpoint từng bước |
| Close | Theo dõi ổn định, đóng incident, ghi action items | Post-incident record |

Người chỉ huy incident cần xác định rõ ai có quyền dừng rollout, ai phê duyệt migration/repair, ai theo dõi nghiệp vụ và ai quyết định mở rộng. Với thay đổi dữ liệu không thể đảo ngược, cần có data owner tham gia quyết định.

## 13. Những sai lầm cần tránh

- **Rollback binary mà không kiểm tra schema:** image cũ chạy được nhưng query hoặc deserialize dữ liệu mới thất bại.
- **Restore database ngay lập tức:** có thể làm mất các giao dịch hợp lệ phát sinh sau snapshot.
- **Chạy reverse migration tự động:** phép biến đổi lossy hoặc side effect đã xảy ra không thể đảo ngược chính xác.
- **Tắt gate hoặc health check để tiếp tục:** làm mất tín hiệu bảo vệ trong lúc sự cố.
- **Tắt feature flag nhưng không đối soát dữ liệu:** ngăn lỗi mới nhưng không sửa side effect cũ.
- **Retry thao tác ngoài không có idempotency:** tạo thanh toán, đơn hàng hoặc email trùng.
- **Promote bản sửa chỉ dựa trên một dashboard:** telemetry có thể đến chậm, thiếu nhãn hoặc chưa đủ mẫu.
- **Cho rằng Blue-Green luôn có thể switch back:** môi trường cũ có thể không tương thích với dữ liệu mới đã ghi.
- **Giữ exception hoặc traffic cap vô thời hạn:** containment tạm thời phải có owner, TTL và điều kiện kết thúc.

## 14. Checklist chọn roll-forward

### Đánh giá rollback

- [ ] Đã xác định version/artifact đang chạy và phạm vi ảnh hưởng.
- [ ] Đã kiểm tra schema, kiểu dữ liệu, enum/status và dữ liệu thực tế được ghi bởi phiên bản mới.
- [ ] Đã kiểm tra message/event, session/token, signing key và consumer compatibility.
- [ ] Đã liệt kê side effect bên ngoài đã xảy ra và khả năng compensation.
- [ ] Đã xác minh backup, reverse replication, RTO/RPO và nguy cơ mất write.
- [ ] Không còn giả định chưa kiểm chứng về khả năng đọc/ghi của phiên bản cũ.

### Containment và sửa tiến về phía trước

- [ ] Đã dừng promote và giới hạn blast radius.
- [ ] Feature flag/kill switch chỉ được dùng khi tương thích với trạng thái dữ liệu hiện tại.
- [ ] Đã bảo toàn log, trace, event offset, snapshot và artifact digest.
- [ ] Hotfix/config/migration có test tái hiện và kiểm tra regression.
- [ ] Migration/repair có checkpoint, idempotency, backup và verify.
- [ ] Side effect được đối soát hoặc compensation theo nghiệp vụ.

### Phát hành và xác minh

- [ ] Chọn Recreate/Rolling Update/Blue-Green/Canary theo khả năng tương thích và blast radius.
- [ ] Bản sửa được kiểm thử với dữ liệu/schema hiện tại và mixed-version nếu cần.
- [ ] Canary có freshness, label completeness, sample adequacy và hard guardrail.
- [ ] Kiểm tra error rate, latency, health, queue, dữ liệu và chỉ số nghiệp vụ.
- [ ] Có checkpoint Go/No-Go, owner, runbook và điều kiện dừng.
- [ ] Ghi lại lý do chọn roll-forward, kết quả và hành động phòng ngừa.

Roll-forward là lựa chọn phù hợp khi phiên bản cũ không thể xử lý an toàn trạng thái dữ liệu hoặc side effect đã hình thành sau phát hành. Hãy giới hạn ảnh hưởng trước, giữ nguyên bằng chứng, xác minh khả năng phục hồi rồi sửa bằng thay đổi tiến về phía trước có kiểm thử và guardrail. Chỉ rollback khi đã chứng minh phiên bản cũ tương thích với trạng thái hiện tại và việc quay lui đáp ứng yêu cầu về dữ liệu, thời gian phục hồi và nghiệp vụ.
