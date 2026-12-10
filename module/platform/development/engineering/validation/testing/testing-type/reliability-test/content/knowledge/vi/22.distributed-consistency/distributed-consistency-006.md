# Split-brain, leader cũ và thao tác từ thành phần không còn quyền

## Phạm vi bài học

Bài này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` — kiểm thử độ tin cậy. Nội dung tập trung vào một nhóm lỗi phân tán có thể làm sai lệch dữ liệu dù hệ thống vẫn trả lời yêu cầu: một leader cũ hoặc một thành phần đã mất quyền điều phối vẫn tiếp tục thực hiện thao tác sau khi hệ thống đã chuyển quyền cho leader mới.

Mục tiêu là xây dựng được kịch bản kiểm thử split-brain, xác minh cơ chế thu hồi quyền và fencing, đo tác động lên SLI/SLO, rồi chứng minh hệ thống phục hồi đúng theo RTO/RPO. Các bài kiểm thử cần kết hợp fault injection, failover, chạy dài hạn và kiểm tra tính nhất quán dữ liệu.

Sau bài học, người học có thể:

- Giải thích vì sao bầu được leader mới chưa đủ để ngăn leader cũ ghi dữ liệu.
- Nhận diện các thành phần có thể tiếp tục dùng quyền cũ: tiến trình leader, worker, consumer, scheduler, client giữ kết nối lâu hoặc yêu cầu đang nằm trong hàng đợi.
- Thiết kế kiểm tra epoch, term, lease, quorum và fencing token.
- Tạo fault injection để tái hiện phân vùng mạng, tiến trình bị treo, thông điệp trễ và failover.
- Định nghĩa invariant, SLI/SLO và bằng chứng cần thu thập để xác minh phục hồi, RTO và RPO.

## 1. Split-brain xảy ra như thế nào?

Trong một hệ thống phân tán, leader thường chịu trách nhiệm điều phối một nhóm thao tác: cấp phát tài nguyên, ghi dữ liệu, phân công công việc, cập nhật trạng thái hoặc phát lệnh tới dịch vụ phụ thuộc. Hệ thống có thể bầu leader mới khi leader hiện tại mất liên lạc hoặc không còn đáp ứng.

Vấn đề xuất hiện khi mất liên lạc không đồng nghĩa với việc tiến trình cũ đã dừng. Một phân vùng mạng có thể khiến hai nhóm node không nhìn thấy nhau. Nhóm có quorum bầu leader mới, trong khi leader cũ vẫn chạy và vẫn tin rằng mình có quyền. Nếu cả hai phía đều có đường ghi tới storage hoặc hệ thống phụ thuộc, chúng có thể cùng thực hiện thao tác.

Đó là split-brain: nhiều thành phần cùng hành xử như thể mình có quyền điều phối độc quyền trên cùng một phạm vi tài nguyên.

Ví dụ với cụm ba node:

1. Ban đầu A là leader ở term 41; B và C là follower.
2. Mạng giữa A và nhóm B-C bị phân vùng. A vẫn chạy và vẫn truy cập được một endpoint ghi dữ liệu.
3. B và C còn quorum, bầu B làm leader ở term 42.
4. Client mới gửi lệnh tới B. Client cũ hoặc worker đang chạy vẫn gửi lệnh tới A.
5. Nếu storage chấp nhận cả hai phía mà không kiểm tra quyền theo term hoặc fencing token, hai leader có thể ghi chồng lấn.
6. Khi mạng hồi phục, A có thể gửi tiếp các thay đổi cũ hoặc cố đồng bộ trạng thái của mình lên cụm.

Việc B được bầu ở term 42 chỉ chứng minh nhóm B-C đã chọn leader mới. Nó không tự động dừng A, đóng kết nối của A, hủy mọi thông điệp đang bay hoặc thu hồi quyền mà storage đã cấp trước đó.

| Thành phần | Điều có thể xảy ra sau failover | Rủi ro |
|---|---|---|
| Leader cũ | Tiếp tục xử lý yêu cầu đã nhận hoặc nhận yêu cầu qua endpoint cũ | Ghi dữ liệu bằng quyền hết hiệu lực |
| Worker được leader cũ tạo ra | Tiếp tục chạy dù leader đã bị thay thế | Tác vụ nền cập nhật trạng thái hoặc tài nguyên sai |
| Consumer | Xử lý lại message đang giữ hoặc message giao trễ | Ghi trùng, đảo thứ tự hoặc phát side effect cũ |
| Client giữ kết nối lâu | Gửi yêu cầu qua TCP session hoặc địa chỉ đã cache | Bỏ qua service discovery mới |
| Scheduler/controller | Phát lệnh theo trạng thái hoặc lease cũ | Hai bộ điều phối cùng quản lý một tài nguyên |
| Request/retry trong hàng đợi | Đến storage sau khi quyền đã đổi | Thao tác cũ được thực hiện muộn |

## 2. Phân biệt quyền điều phối, tính sẵn sàng và tính nhất quán

Ba khái niệm này liên quan nhưng không thể thay thế nhau.

- **Quyền điều phối (authority):** thành phần nào hiện được phép thực hiện thao tác có tính quyết định trên một phạm vi tài nguyên.
- **Tính sẵn sàng (availability):** hệ thống có thể tiếp tục phục vụ yêu cầu hợp lệ hay không.
- **Tính nhất quán (consistency):** các thao tác được quan sát và lưu trữ có tuân thủ mô hình nhất quán đã cam kết hay không.

Một hệ thống có thể khôi phục tính sẵn sàng nhanh nhưng vẫn nhận ghi từ leader cũ, dẫn tới dữ liệu không nhất quán. Ngược lại, hệ thống có thể từ chối ghi trong lúc không xác định được quyền để bảo vệ dữ liệu; đây là lựa chọn ưu tiên an toàn hơn là tiếp tục phục vụ mọi yêu cầu.

Khi thiết kế kiểm thử, hãy tách hai nhóm thuộc tính:

**Safety — điều không được phép xảy ra**

- Không có hai authority hợp lệ cùng ghi trên một phạm vi tài nguyên tại cùng thời điểm.
- Một thao tác mang token cũ không thể ghi đè trạng thái đã được token mới bảo vệ.
- Một request đã hết quyền không tạo side effect mới ở database, queue, object store hoặc dịch vụ bên ngoài.
- Trạng thái đã xác nhận thành công không bị mất sau failover trong giới hạn durability đã cam kết.
- Việc node cũ quay lại không làm trạng thái mới bị thay thế bằng snapshot lỗi thời.

**Liveness — điều cuối cùng phải xảy ra**

- Khi một nhóm node đủ điều kiện có quorum và các phụ thuộc cần thiết hoạt động, hệ thống có thể bầu leader và tiếp tục phục vụ.
- Thành phần cũ cuối cùng nhận biết mình đã mất quyền, dừng nhận việc mới và hoàn tất hoặc hủy công việc đang chạy theo chính sách.
- Node cũ có thể gia nhập lại cụm sau khi đồng bộ đúng trạng thái và được cấp quyền mới.
- Thời gian failover và phục hồi nằm trong mục tiêu vận hành đã xác định.

Một bài kiểm thử tốt phải kiểm tra cả safety lẫn liveness. Chỉ đo thời gian bầu leader không chứng minh được rằng dữ liệu an toàn.

## 3. Term, epoch, lease, quorum và fencing token

### 3.1. Term hoặc epoch

Term/epoch là số thế hệ quyền điều phối. Mỗi lần quyền được chuyển sang một thế hệ mới, giá trị này phải tăng đơn điệu trong phạm vi tài nguyên được bảo vệ.

Ví dụ:

| Sự kiện | Leader | Term |
|---|---|---:|
| Cụm ổn định | A | 41 |
| A mất quorum, B được bầu | B | 42 |
| B gặp sự cố, C được bầu | C | 43 |
| A khởi động lại và gia nhập | C vẫn là leader | 43 |

A không thể tự đặt term thành 44 chỉ vì tiến trình khởi động lại. Giá trị term phải đến từ cơ chế điều phối có tính nhất quán, chẳng hạn log consensus hoặc một nguồn cấp thế hệ có bảo đảm tuyến tính. Bộ đếm cục bộ, đồng hồ máy hoặc giá trị lưu trong bộ nhớ tiến trình không đủ để làm nguồn quyền hạn.

### 3.2. Fencing token

Fencing token là một giá trị tăng đơn điệu gắn với quyền thực hiện thao tác. Mỗi yêu cầu ghi hoặc side effect quan trọng mang theo token. Tài nguyên đích ghi nhớ token lớn nhất đã chấp nhận và từ chối yêu cầu có token nhỏ hơn.

Giả sử:

- A được cấp token 41.
- Sau failover, B được cấp token 42.
- Storage đã chấp nhận thao tác của B với token 42.
- Một request cũ từ A đến storage với token 41.

Storage phải từ chối request của A vì 41 nhỏ hơn token đang được bảo vệ là 42. Quy tắc này vẫn hoạt động dù A chưa nhận được thông báo mất quyền, chưa dừng tiến trình hoặc vẫn giữ kết nối mạng tới storage.

Fencing chỉ có hiệu lực nếu **đích thực hiện side effect kiểm tra token**. Kiểm tra ở API gateway nhưng để worker ghi trực tiếp vào database bằng credential cũ sẽ tạo đường vòng. Mọi đường ghi quan trọng cần cùng tuân thủ cơ chế bảo vệ.

Một cách mô tả logic cập nhật ở tầng dữ liệu:

    BEGIN TRANSACTION;

    -- Khóa hàng tài nguyên để việc kiểm tra và cập nhật có thứ tự.
    SELECT fencing_token
      FROM protected_resource
     WHERE resource_id = :resource_id
       FOR UPDATE;

    -- Nếu token của request nhỏ hơn token đã lưu, từ chối.
    -- Nếu token hợp lệ, cập nhật dữ liệu và giữ token lớn nhất.
    UPDATE protected_resource
       SET value = :new_value,
           fencing_token = GREATEST(fencing_token, :request_token)
     WHERE resource_id = :resource_id
       AND fencing_token <= :request_token;

    -- Nếu không có hàng được cập nhật, trả lỗi stale authority.
    COMMIT;

Đoạn trên là minh họa nguyên tắc; triển khai thực tế phải bảo đảm việc khóa, kiểm tra token, ghi dữ liệu nghiệp vụ và cập nhật token nằm trong cùng transaction hoặc một cơ chế tương đương có tính nguyên tử. Nếu dữ liệu nghiệp vụ và token được ghi ở hai transaction độc lập, lỗi giữa hai bước có thể tạo lỗ hổng.

Cần phân biệt fencing với idempotency:

- Fencing ngăn một thế hệ quyền cũ tiếp tục tác động sau khi thế hệ mới đã được chấp nhận.
- Idempotency ngăn một thao tác hợp lệ bị thực hiện nhiều lần khi client retry.
- Deduplication nhận diện một operation ID đã được xử lý.
- Version check hoặc compare-and-swap bảo vệ cập nhật dựa trên phiên bản dữ liệu.

Một hệ thống có thể cần đồng thời cả bốn cơ chế.

### 3.3. Lease

Lease cấp quyền trong một khoảng thời gian. Leader phải gia hạn lease trước khi hết hạn; nếu không, thành phần khác có thể giành quyền.

Lease giúp giới hạn thời gian một authority được xem là còn hiệu lực, nhưng không đảm bảo tiến trình cũ tự dừng đúng lúc lease hết hạn. Tiến trình có thể bị pause dài, lệch đồng hồ, mất phản hồi gia hạn hoặc không nhận được thông báo thu hồi. Khi tiếp tục chạy, nó có thể phát lệnh với giả định cũ.

Khi kiểm thử lease, cần xem xét:

- Đồng hồ được dùng là monotonic hay wall clock.
- Mức clock skew tối đa được giả định giữa các node.
- Thời gian dành cho gia hạn và safety margin.
- Hành vi khi phản hồi gia hạn bị trễ hoặc bị mất.
- Tiến trình bị pause lâu hơn TTL rồi chạy lại.
- Request được tạo trước khi lease hết hạn nhưng đến storage sau khi quyền mới đã được cấp.

Lease nên đi cùng fencing token ở tài nguyên đích. Lease quyết định khoảng thời gian quyền được cấp; fencing bảo vệ tài nguyên khỏi thao tác cũ đến muộn.

### 3.4. Quorum

Quorum giúp nhóm node có đủ phiếu bầu quyết định leader theo thuật toán consensus. Với cụm ba node, đa số là hai node. Nhóm chỉ có một node không thể tự xác nhận quyền leader mới nếu giao thức yêu cầu majority.

Tuy nhiên, quorum chỉ bảo vệ các đường đi thực sự tham gia vào giao thức consensus. Nếu một storage độc lập vẫn nhận ghi từ node thiểu số, hoặc một worker có credential không bị thu hồi, quorum không ngăn được side effect đó. Kiểm thử phải xác minh quyền ở nơi dữ liệu hoặc hành động thực sự được commit.

## 4. Những thao tác từ thành phần đã mất quyền

Đừng chỉ kiểm thử request mới sau failover. Nhiều lỗi xuất hiện ở công việc đã bắt đầu trước thời điểm chuyển quyền.

**Request đang xử lý:** A đã nhận lệnh, bắt đầu tính toán rồi bị pause. B được bầu và ghi trạng thái mới. A chạy lại, ghi kết quả cũ. Cần xác minh storage từ chối token cũ dù request được khởi tạo trước failover.

**Message đang chờ:** A đã publish message vào queue nhưng consumer xử lý sau khi B nắm quyền. Message cần mang operation ID và thông tin thế hệ nếu tác vụ bị giới hạn theo authority. Consumer phải kiểm tra trạng thái quyền hoặc thực hiện thao tác qua một sink có fencing.

**Retry trễ:** client gửi request tới A, timeout rồi retry qua B. Request đầu có thể vẫn được xử lý. Cần dùng idempotency key để không tạo hai side effect, đồng thời dùng fencing để request từ thế hệ cũ không ghi sau thế hệ mới.

**Kết nối cũ:** DNS hoặc service discovery đã cập nhật nhưng client giữ TCP connection tới A. Thay đổi endpoint không tự đóng kết nối đang mở. Server và storage vẫn phải kiểm tra quyền trên từng thao tác.

**Worker sống lâu:** leader A đã bị thay thế nhưng worker do A khởi tạo vẫn có lịch chạy. Worker cần kiểm tra quyền ngay trước side effect; nếu công việc có nhiều bước, cần xác minh lại quyền tại các ranh giới ghi quan trọng.

**Tác vụ bên ngoài:** A đã gửi yêu cầu thanh toán, gửi email, cấp phát tài nguyên cloud hoặc gọi API đối tác. Không thể giả định rollback database sẽ đảo ngược side effect bên ngoài. Dùng idempotency key, operation ID, outbox/inbox, trạng thái workflow và cơ chế đối soát phù hợp. Nếu đối tác hỗ trợ fencing hoặc version condition, hãy kiểm tra chúng ở phía đối tác.

## 5. Xác định invariant trước khi fault injection

Trước khi làm gián đoạn mạng, hãy viết rõ điều kiện mà hệ thống phải luôn giữ. Invariant cần quan sát được qua log, database hoặc audit record; câu như “hệ thống vẫn ổn định” không đủ để kết luận.

Một bộ invariant thường dùng:

1. **Một authority cho mỗi phạm vi:** tại một thời điểm chỉ có một thế hệ được chấp nhận ghi cho một resource hoặc shard.
2. **Token đơn điệu:** token được cấp mới lớn hơn token trước; token không bị tái sử dụng sau restart, restore hoặc rollback.
3. **Từ chối token cũ:** sau khi sink đã chấp nhận token mới, mọi thao tác có token nhỏ hơn đều bị từ chối.
4. **Không side effect sau khi bị từ chối:** request stale không được cập nhật bảng khác, publish message, phát event hoặc gọi dịch vụ phụ thuộc.
5. **Không mất ghi đã xác nhận:** các ghi đã được xác nhận thành công phải còn tồn tại sau failover theo cam kết durability.
6. **Không hồi sinh trạng thái cũ:** node cũ gia nhập lại không được ghi đè log, snapshot hoặc trạng thái mới hơn.
7. **Retry an toàn:** một operation ID được retry không tạo kết quả nghiệp vụ trùng lặp.
8. **Phục hồi có kiểm soát:** node cũ chỉ nhận việc sau khi đồng bộ và được cấp quyền hợp lệ.

Xác định rõ phạm vi của token. Một token toàn cụm có thể đơn giản nhưng gây tranh chấp không cần thiết; token theo shard hoặc resource có thể phù hợp hơn nhưng cần bảo đảm không dùng nhầm token giữa các phạm vi. Trong log, luôn ghi cả resource ID, operation ID, leader ID và token để truy vết.

## 6. Chuẩn bị môi trường kiểm thử

Môi trường kiểm thử nên gần với topology thực tế nhưng có thể tái lập và quan sát được.

- Cụm có ít nhất ba node nếu thuật toán bầu leader dựa trên majority; ghi lại vai trò và term hiện tại.
- Một storage hoặc service đích thực hiện kiểm tra fencing token.
- Client có thể giữ kết nối lâu, retry và gửi request tới endpoint cũ.
- Worker hoặc consumer có khả năng giữ công việc đang xử lý qua thời điểm failover.
- Công cụ fault injection có thể tạo partition theo cặp node, drop packet, delay, reorder hoặc giới hạn băng thông.
- Cơ chế pause/resume tiến trình hoặc tạo CPU starvation để mô phỏng node còn sống nhưng không theo kịp heartbeat.
- Đồng hồ và log có timestamp đồng bộ đủ để dựng timeline; nếu thử clock skew, phải ghi rõ độ lệch được tiêm vào.
- Correlation ID, operation ID, leader ID, term và fencing token xuất hiện trong log hoặc trace.
- Snapshot dữ liệu ban đầu và bộ dữ liệu kiểm tra để phát hiện mất, trùng hoặc ghi đè.

Trước khi chạy, ghi lại cấu hình quorum, thời hạn lease, heartbeat interval, election timeout, retry policy, durability mode và SLO liên quan. Không đổi nhiều tham số cùng lúc trong một lần chạy, vì khó xác định nguyên nhân của kết quả.

Tạo dữ liệu có thể đối soát: mỗi thao tác ghi có ID duy nhất, sequence number hoặc version; lưu danh sách các thao tác đã gửi, đã được xác nhận, bị từ chối và trạng thái cuối cùng quan sát được. Với thao tác không thể đọc lại trực tiếp, dùng audit log hoặc event ledger.

## 7. Ma trận kịch bản kiểm thử

| Kịch bản | Fault injection | Điều cần xác minh |
|---|---|---|
| Partition leader khỏi majority | Cắt kết nối A với B-C nhưng giữ đường A tới storage | B được bầu; storage từ chối token của A sau khi chấp nhận token của B |
| Partition hai chiều | Chia cụm thành nhóm majority và minority | Minority không tự nhận quyền ghi; không có hai authority được chấp nhận |
| Heartbeat trễ nhưng tiến trình còn sống | Delay/drop heartbeat hoặc pause A rồi resume | A không thể ghi bằng token cũ sau failover |
| Request đến muộn | Giữ request token cũ trên proxy rồi thả sau khi B ghi | Request stale bị từ chối; không có side effect phụ |
| Retry qua endpoint mới | Cho request đầu timeout, retry cùng operation ID qua B | Chỉ có một kết quả nghiệp vụ; response không tạo trạng thái mơ hồ |
| Worker cũ tiếp tục chạy | Giữ worker của A chạy xuyên qua failover | Worker không thể commit sau khi token mới được chấp nhận |
| Leader mới mất quorum nhanh | Tạo hai lần failover liên tiếp | Token tăng đơn điệu; token của các thế hệ trước đều bị từ chối |
| Node cũ tái gia nhập | Heal partition và cho A đồng bộ lại | A nhận trạng thái mới, không phát lại ghi cũ hoặc ghi đè dữ liệu |
| Storage restart/restore | Khởi động lại hoặc phục hồi snapshot storage theo kịch bản | Giá trị fencing không bị lùi về token cũ; stale leader không được chấp nhận |
| Queue redelivery | Làm consumer mất ack để message được giao lại | Deduplication/idempotency giữ đúng kết quả; fencing vẫn được kiểm tra |
| Lỗi phụ thuộc ngoài | Làm API đối tác timeout sau khi đã nhận request | Trạng thái workflow có thể đối soát; retry không tạo side effect trùng |
| Chạy dài hạn | Lặp partition, failover, heal và retry trong nhiều chu kỳ | Không rò rỉ lease, token không reset, dữ liệu không dần phân kỳ |

Với mỗi kịch bản, xác định trước:

- Điều kiện bắt đầu và trạng thái ban đầu.
- Lỗi được tiêm vào thành phần nào, trong bao lâu và theo hướng nào.
- Operation ID và token nào được dùng ở mỗi request.
- Kết quả mong đợi và invariant tương ứng.
- Log, metric, trace và bản ghi dữ liệu nào chứng minh kết quả.
- Tiêu chí dừng để tránh làm hỏng môi trường hoặc lan sang hệ thống ngoài phạm vi.

## 8. Kịch bản chi tiết: leader cũ vẫn truy cập được storage

Đây là kịch bản nền tảng để chứng minh fencing thực sự được áp dụng tại nơi commit dữ liệu.

**Trạng thái ban đầu**

- Cụm A, B, C có quorum.
- A là leader với term/token 41.
- Storage đang ghi nhận fencing token 41.
- Client X và worker W đang giữ kết nối tới A.
- Bộ dữ liệu có version ban đầu 100.

**Thực hiện**

1. Gửi một số thao tác hợp lệ qua A. Ghi lại operation ID, token và các thao tác đã được xác nhận.
2. Dùng network proxy cô lập A khỏi B và C, nhưng giữ đường A tới storage. Không kill A.
3. Chờ B-C bầu B làm leader với token 42. Xác minh term mới được ghi nhận.
4. Gửi thao tác mới qua B để storage chấp nhận token 42.
5. Cho client X tiếp tục gửi request qua kết nối cũ tới A.
6. Resume worker W hoặc thả request đã bị proxy giữ từ trước. Các thao tác này vẫn mang token 41.
7. Kiểm tra phản hồi của storage, audit log, bảng nghiệp vụ, queue và mọi side effect liên quan.
8. Heal partition. Để A gia nhập lại cụm, tải trạng thái mới và thử một thao tác trước khi A nhận quyền mới.
9. Chạy đối soát dữ liệu và kiểm tra lịch sử token.

**Kết quả mong đợi**

- B được chấp nhận làm authority mới theo giao thức quorum.
- Sau khi storage chấp nhận token 42, mọi request token 41 bị từ chối tại sink.
- Request stale không tạo cập nhật nghiệp vụ, event hoặc side effect phụ.
- Retry của một operation ID không tạo kết quả trùng.
- A không thể tiếp tục ghi chỉ vì nó còn chạy hoặc còn kết nối tới storage.
- Sau khi tái gia nhập, A chỉ hoạt động như follower cho tới khi được cấp token hợp lệ.
- Dữ liệu cuối cùng thỏa invariant và không có ghi đã xác nhận nào bị mất ngoài giới hạn RPO đã công bố.

Nếu request token 41 đến storage trước thao tác token 42, storage có thể chấp nhận nó tùy theo thứ tự commit. Điều cần chứng minh là sau khi token 42 đã được chấp nhận, token 41 không thể commit về sau. Đừng kết luận lỗi chỉ từ thời điểm client gửi request; phải đối chiếu thứ tự commit tại sink.

**Điều kiện thất bại**

- A và B đều được storage chấp nhận ghi sau khi token 42 đã được ghi nhận.
- Storage chỉ kiểm tra quyền ở một API path, còn đường ghi khác bỏ qua fencing.
- Token bị reset hoặc giảm sau restart, restore hay leader election.
- Request stale bị báo lỗi ở API nhưng vẫn phát event hoặc cập nhật một bảng khác.
- A quay lại và đồng bộ dữ liệu cũ đè lên dữ liệu mới.
- Operation ID retry tạo hai giao dịch nghiệp vụ.

## 9. Đo SLI/SLO cho split-brain và failover

SLI phải phản ánh kết quả quan sát được ở resource đích, không chỉ trạng thái mà control plane tự báo cáo. Một leader có thể tự nhận mình là leader; điều đó không chứng minh storage chấp nhận đúng một authority.

| SLI | Cách đo | Ý nghĩa |
|---|---|---|
| Số authority cùng được chấp nhận | Đếm token/leader khác nhau có thao tác commit chồng lấn trên cùng resource | Phát hiện split-brain thực tế |
| Tỷ lệ stale write được chấp nhận | Số request token cũ được commit / tổng request stale đã thử | Mục tiêu an toàn thường là 0 |
| Tỷ lệ từ chối stale đúng | Request token cũ bị từ chối đúng / tổng request stale | Đo độ phủ của fencing |
| Thời gian failover | Từ lúc tiêm lỗi tới khi hệ thống phục vụ ổn định theo SLO | Đo liveness |
| Thời gian phục hồi node cũ | Từ lúc heal partition tới khi node đồng bộ và đủ điều kiện tham gia | Đo khả năng tái gia nhập |
| Dữ liệu phân kỳ sau đối soát | Số invariant hoặc record không khớp sau recovery | Đo tính toàn vẹn |
| Mất ghi đã xác nhận | Số operation đã ack nhưng không tồn tại sau recovery | Đo durability và RPO |
| Side effect trùng | Số operation ID tạo nhiều kết quả ngoài dự kiến | Đo hiệu quả idempotency |
| Replication lag | Độ trễ hoặc khoảng cách version giữa leader và replica | Giải thích cửa sổ phục hồi |

Ví dụ định nghĩa mục tiêu SLO (giá trị cụ thể phải lấy từ cam kết của hệ thống):

- Không chấp nhận bất kỳ stale write nào sau khi sink đã ghi nhận token mới.
- Không có hai authority cùng được storage chấp nhận trên một resource.
- p95 thời gian failover nhỏ hơn ngưỡng vận hành đã thống nhất.
- Tất cả ghi đã xác nhận tuân thủ durability contract sau phục hồi.
- Số bản ghi phân kỳ sau đối soát bằng 0 đối với các invariant bắt buộc.

Không tự chọn ngưỡng thời gian hoặc tỷ lệ phần trăm chỉ để làm bài kiểm thử có vẻ đạt. Hãy lấy ngưỡng từ SLO hiện hành, phân loại môi trường và ghi rõ nếu chưa có mục tiêu chính thức. Một lần chạy có thể đạt availability SLO nhưng vẫn thất bại safety; hai nhóm kết quả phải được báo cáo riêng.

## 10. Xác minh RTO và RPO

RTO và RPO đo hai khía cạnh khác nhau:

- **RTO (Recovery Time Objective):** thời gian tối đa cho phép để khôi phục dịch vụ về trạng thái đáp ứng tiêu chí vận hành đã định.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, thường biểu diễn bằng thời gian hoặc vị trí giao dịch cuối cùng phải còn sau phục hồi.

Với kiểm thử leader failover:

**Đo RTO**

1. Ghi timestamp lúc fault injection bắt đầu.
2. Ghi các mốc phát hiện lỗi, bắt đầu election, leader mới được xác nhận và request hợp lệ đầu tiên được phục vụ.
3. Chỉ kết thúc RTO khi các SLI bắt buộc trở lại ngưỡng SLO, không chỉ khi health endpoint trả 200.
4. Lặp lại nhiều lần và báo cáo p50, p95, p99 hoặc phân vị mà quy trình vận hành yêu cầu.
5. So sánh kết quả với RTO mục tiêu và ghi rõ thời gian nào được tính vào phạm vi.

**Đo RPO**

1. Gắn operation ID và sequence number cho từng ghi.
2. Ghi riêng các thao tác đã gửi, đã được xác nhận thành công, đang chờ và bị từ chối.
3. Sau failover và recovery, đọc dữ liệu từ đường truy cập chuẩn và đối chiếu với ledger.
4. Xác định thao tác cuối cùng đã được xác nhận trước sự cố và kiểm tra nó có còn tồn tại.
5. Phân biệt thao tác chưa có ack với thao tác đã được xác nhận. Một request timeout có thể đã commit; cần truy vấn theo operation ID để xác định kết quả thay vì tự coi là mất dữ liệu.
6. Báo cáo khoảng mất dữ liệu hoặc số sequence bị thiếu theo định nghĩa RPO của hệ thống.

RTO không nên được đo đến thời điểm leader mới vừa được bầu nếu service vẫn từ chối ghi hợp lệ, replication chưa an toàn hoặc dữ liệu chưa được đối soát. RPO cũng không nên chỉ dựa vào snapshot gần nhất nếu hệ thống có log giao dịch hoặc xác nhận durability ở tầng khác.

## 11. Chạy dài hạn và kiểm tra nhiều chu kỳ

Một lần failover thành công chưa đủ chứng minh hệ thống đáng tin cậy. Lỗi có thể tích lũy qua nhiều chu kỳ: lease không được dọn, worker cũ còn sống, token bị tái sử dụng, hàng đợi giữ message quá lâu hoặc replica khôi phục sai thứ tự.

Thiết kế bài chạy dài hạn với chu kỳ có kiểm soát:

1. Chạy tải nền đại diện cho hoạt động bình thường.
2. Tiêm một lỗi có giới hạn, chẳng hạn partition leader hoặc delay heartbeat.
3. Chờ failover và xác minh fencing.
4. Heal lỗi, cho node cũ đồng bộ lại.
5. Đối soát dữ liệu, operation ID và side effect.
6. Đợi hệ thống ổn định theo tiêu chí đã định rồi mới bắt đầu chu kỳ kế tiếp.
7. Lặp lại với biến thể về thời lượng, vị trí lỗi và node được chọn.

Trong quá trình chạy, theo dõi:

- Term/epoch và fencing token có tăng đơn điệu qua tất cả chu kỳ hay không.
- Số worker, connection, lease và consumer session cũ còn tồn tại.
- Hàng đợi có tăng backlog sau mỗi failover không.
- Replication lag có trở về mức bình thường không.
- Tỷ lệ stale request bị từ chối có thay đổi theo thời gian không.
- Dữ liệu có tăng dần số bản ghi trùng, thiếu hoặc không thể đối soát không.
- CPU, memory, file descriptor và connection pool có rò rỉ sau mỗi lần phục hồi không.

Nên có giới hạn an toàn cho số lần fault injection, tải và thời gian partition. Khi invariant bị vi phạm, dừng kịch bản, lưu bằng chứng và giữ trạng thái để điều tra; không tự động chạy tiếp rồi làm mất dấu nguyên nhân.

## 12. Bằng chứng và đối soát sau phục hồi

Kết luận “đã phục hồi” phải dựa trên nhiều lớp bằng chứng:

**Control plane**

- Lịch sử election, term, leader ID và quorum.
- Lease cấp, gia hạn, hết hạn hoặc bị thu hồi.
- Thời điểm node cũ bị đánh dấu stale và thời điểm được phép gia nhập lại.

**Data plane**

- Fencing token được lưu tại sink.
- Request được chấp nhận hoặc từ chối, kèm resource ID, operation ID và token.
- Commit log, version dữ liệu và transaction outcome.
- Trace của request đi qua gateway, worker, queue và storage.

**Nghiệp vụ**

- Ledger các operation ID đã gửi và trạng thái cuối.
- Kiểm tra số dư, số lượng, trạng thái đơn hàng hoặc invariant nghiệp vụ tương ứng.
- Danh sách side effect ngoài hệ thống và kết quả đối soát với đối tác.
- Bằng chứng idempotency/deduplication đã ngăn xử lý trùng.

**Phục hồi**

- Snapshot/version trước và sau failover.
- Replication lag trước khi node cũ được đưa lại vào phục vụ.
- Kết quả kiểm tra stale write sau khi heal partition.
- RTO, RPO và các SLI trở lại SLO.

Khi phát hiện divergence, phân loại rõ: mất ghi, ghi trùng, ghi đè bởi dữ liệu cũ, sai thứ tự, side effect trùng hoặc trạng thái chưa xác định do timeout. Mỗi loại cần cách khắc phục khác nhau. Không dùng một phép so sánh tổng số bản ghi duy nhất để kết luận dữ liệu đúng; hai bản ghi có thể cùng tồn tại nhưng trạng thái nghiệp vụ vẫn sai.

## 13. Lỗi thiết kế và lỗi kiểm thử thường gặp

- **Chỉ kill leader cũ:** tình huống này bỏ qua trường hợp tiến trình cũ vẫn chạy sau network partition hoặc pause. Hãy thử cả partition và pause/resume.
- **Chỉ kiểm tra election:** leader mới được bầu không chứng minh storage đã từ chối leader cũ. Hãy gửi request stale trực tiếp tới sink.
- **Chỉ kiểm tra API gateway:** worker, consumer hoặc kết nối cũ có thể đi đường khác. Liệt kê mọi đường tạo side effect.
- **Dùng timestamp làm token:** đồng hồ có thể lệch hoặc lùi sau restore. Dùng thế hệ được cấp theo cơ chế có tính nhất quán.
- **Tin rằng lease hết hạn sẽ dừng tiến trình:** tiến trình có thể tiếp tục chạy. Bảo vệ tài nguyên bằng fencing.
- **Lưu token ở nơi có thể rollback độc lập:** restore snapshot cũ có thể làm token lùi. Cần cơ chế bảo vệ monotonicity qua recovery.
- **Chỉ thử request mới:** request đang xử lý, message trễ và retry thường là nguồn lỗi khó tái hiện hơn.
- **Bỏ qua side effect ngoài database:** transaction rollback không hoàn tác email, thanh toán hoặc API đối tác.
- **Không có operation ID:** khó phân biệt retry hợp lệ với xử lý trùng.
- **Đánh giá RTO bằng health check:** health endpoint có thể khỏe trong khi đường ghi chưa an toàn hoặc chưa đạt SLO.
- **Không lưu timeline:** thiếu timestamp, token và correlation ID khiến không thể xác định thứ tự commit.
- **Chạy nhiều fault cùng lúc mà không có giả thuyết:** kết quả khó quy nguyên nhân và khó tái lập.

## 14. Checklist thực hiện

Trước khi chạy:

- [ ] Xác định resource hoặc shard cần bảo vệ.
- [ ] Viết invariant safety và liveness có thể kiểm chứng.
- [ ] Xác định nguồn cấp term/epoch và fencing token.
- [ ] Xác minh mọi sink có side effect đều kiểm tra quyền.
- [ ] Chuẩn bị operation ID, ledger và dữ liệu đối soát.
- [ ] Ghi lại quorum, lease, timeout, retry và durability policy.
- [ ] Chọn SLI/SLO, RTO/RPO và ngưỡng dừng.

Trong khi chạy:

- [ ] Ghi nhận leader ID, term và token ở mỗi thao tác.
- [ ] Tạo partition hoặc pause mà không dừng leader cũ.
- [ ] Bầu leader mới và gửi thao tác hợp lệ.
- [ ] Phát lại request, worker và message từ thế hệ cũ.
- [ ] Kiểm tra từ chối stale tại sink và mọi side effect liên quan.
- [ ] Ghi timeline, metric, trace và kết quả commit.

Sau khi chạy:

- [ ] Heal partition và kiểm tra node cũ tái gia nhập.
- [ ] Xác minh token không lùi hoặc tái sử dụng.
- [ ] Đối soát operation ID, dữ liệu và side effect.
- [ ] Tính RTO/RPO theo tiêu chí đã định.
- [ ] So sánh SLI với SLO và lưu bằng chứng.
- [ ] Ghi rõ giới hạn, lỗi tái hiện được và hành động khắc phục.

## 15. Mẫu báo cáo kết quả

Một báo cáo kiểm thử có thể dùng cấu trúc sau:

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã định danh duy nhất của lần chạy |
| Mục tiêu | Invariant hoặc SLO cần xác minh |
| Topology | Node, quorum, leader ban đầu và storage |
| Cấu hình | Election timeout, lease TTL, retry, durability |
| Fault injection | Loại lỗi, node chịu lỗi, thời điểm bắt đầu/kết thúc |
| Token timeline | Leader ID, term và fencing token theo thời gian |
| Operations | Operation ID, trạng thái gửi/ack/commit/reject |
| Kết quả safety | Stale write, dual authority, side effect trùng, divergence |
| Kết quả liveness | Thời gian election, failover và tái gia nhập |
| RTO/RPO | Giá trị đo được, mục tiêu và cách tính |
| Bằng chứng | Log, trace, metric, commit record, ledger |
| Kết luận | PASS/FAIL theo từng invariant và SLO |
| Hạn chế | Điều kiện chưa được mô phỏng hoặc chưa có bằng chứng |

Không gộp mọi tiêu chí thành một nhãn PASS duy nhất. Ví dụ, failover có thể đạt RTO nhưng stale write vẫn được chấp nhận; trường hợp đó phải được báo là đạt mục tiêu thời gian nhưng thất bại safety.

## Kết luận

Split-brain là lỗi về quyền điều phối có thể tồn tại sau khi hệ thống đã bầu leader mới. Leader cũ, worker, client giữ kết nối, consumer hoặc request đang nằm trong hàng đợi đều có thể tiếp tục thực hiện thao tác bằng quyền đã lỗi thời. Vì vậy, kiểm thử độ tin cậy phải theo dõi quyền tới tận nơi commit dữ liệu hoặc tạo side effect.

Hãy kết hợp quorum và cơ chế election với term/epoch tăng đơn điệu, fencing token được kiểm tra tại sink, idempotency cho retry và quy trình tái gia nhập có kiểm soát. Fault injection cần giữ leader cũ còn sống, tạo request trễ, thử worker cũ và lặp nhiều chu kỳ. Bằng chứng cuối cùng phải cho thấy stale operation bị từ chối, dữ liệu đã xác nhận được bảo toàn, node cũ không ghi đè trạng thái mới và dịch vụ phục hồi trong giới hạn SLI/SLO, RTO/RPO đã công bố.
