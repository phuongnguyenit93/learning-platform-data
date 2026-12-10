# Khôi phục sau phân vùng mạng và giải quyết xung đột

## Mục tiêu

Phân vùng mạng xảy ra khi các nhóm node không thể trao đổi thông tin với nhau hoặc chỉ trao đổi được một phần. Một cụm database có thể bị tách thành hai nhóm replica; hai region có thể mất kết nối; service có thể liên lạc được với gateway nhưng không tới được quorum; hoặc một chiều truyền thông bị lỗi khiến node A nhìn thấy node B trong khi B không nhận được phản hồi từ A. Trong thời gian đó, mỗi nhóm có thể quan sát một trạng thái khác nhau của hệ thống.

Khi kết nối được khôi phục, các node phải hội tụ về một trạng thái dữ liệu hợp lệ. Nếu trong lúc phân vùng cả hai phía đều nhận ghi, hệ thống có thể có các cập nhật xung đột. Nếu một phía tiếp tục phục vụ trong khi phía kia bị cô lập, việc chọn dữ liệu thắng, hợp nhất thay đổi hoặc bù trừ nghiệp vụ phải tuân theo quy tắc đã thiết kế. Khôi phục mạng đơn thuần không đồng nghĩa dữ liệu đã nhất quán.

Bài học này thuộc chương **Nhất quán phân tán** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách hiểu phân vùng mạng, lựa chọn hành vi đọc/ghi khi mất kết nối, sử dụng quorum và fencing để tránh split brain, phát hiện và giải quyết conflict, đồng bộ lại replica, kiểm tra failover/failback và xác minh dữ liệu theo RPO/RTO. Mục tiêu là xây dựng thí nghiệm chứng minh hệ thống phục hồi an toàn sau partition, không âm thầm làm mất cập nhật hoặc tạo trạng thái nghiệp vụ không hợp lệ.

## 1. Phân vùng mạng là gì?

Phân vùng mạng (network partition) là tình trạng một phần node hoặc failure domain không thể trao đổi thông tin cần thiết với phần còn lại trong một khoảng thời gian. Các node có thể vẫn chạy bình thường, CPU và disk vẫn hoạt động, nhưng thông điệp giữa các nhóm bị mất, bị trì hoãn hoặc không thể xác nhận.

Một partition có thể là:
- **Hai chiều:** cả hai nhóm đều không thể liên lạc qua lại.
- **Một chiều:** A gửi được tới B nhưng phản hồi từ B không tới A, hoặc ngược lại.
- **Theo cặp node:** một số liên kết lỗi trong khi các liên kết khác vẫn tốt.
- **Theo vùng:** region hoặc zone bị cô lập khỏi phần còn lại.
- **Theo control plane/data plane:** node không nhận được lệnh điều phối nhưng traffic ứng dụng vẫn đi qua, hoặc ngược lại.

Phân vùng mạng khác với việc một node bị dừng. Node bị cô lập có thể tiếp tục xử lý request đã nhận, giữ dữ liệu cục bộ và thậm chí chấp nhận ghi nếu thiết kế cho phép. Chính sự khác biệt về khả năng quan sát và ra quyết định giữa các nhóm node tạo ra nguy cơ split brain và conflict.

### Phân biệt partition với latency cao

Latency cao, packet loss hoặc connection reset có thể là triệu chứng dẫn tới partition, nhưng không phải lúc nào cũng tạo ra một partition ổn định. Một đường truyền chậm có thể làm timeout ở một số request trong khi request khác vẫn thành công. Hệ thống cần kiểm thử cả:
- Mất hoàn toàn liên lạc.
- Mất gói theo tỷ lệ.
- Độ trễ tăng vượt timeout.
- Kết nối bị reset liên tục.
- Chỉ một chiều truyền thông bị chặn.
- Kết nối chập chờn và phục hồi từng phần.

Nếu chỉ thử ngắt hoàn toàn network, nhóm có thể bỏ sót lỗi do timeout không đồng nhất, retry và trạng thái kết quả chưa rõ.

## 2. Phân vùng mạng ảnh hưởng tới trạng thái phân tán như thế nào?

Trong hệ thống có nhiều replica, mỗi node giữ một phần trạng thái hoặc một bản sao dữ liệu. Khi liên lạc bị gián đoạn:
- Node không biết cập nhật mới nhất ở phía còn lại.
- Leader có thể mất khả năng xác nhận quorum.
- Follower không nhận được log entry hoặc heartbeat.
- Hai nhóm có thể cùng tin rằng mình có quyền phục vụ.
- Client khác nhau có thể được route tới các phía khác nhau.
- Retry có thể gửi cùng logical operation tới nhiều replica.
- Đồng hồ hoặc timeout khác nhau có thể làm các node đánh giá leader lease không giống nhau.

Một lỗi mạng vì vậy có thể chuyển thành lỗi nhất quán dữ liệu, dù từng node vẫn trả response hợp lệ.

### Ví dụ cụm ba node

Giả sử cụm có ba node A, B và C, trong đó A là leader, B và C là follower. Nếu A bị tách khỏi B và C:
- A có thể mất quorum.
- B và C có thể bầu leader mới theo giao thức consensus.
- Nếu A vẫn nhận ghi mà không bị fencing, hai phía có thể tạo lịch sử ghi khác nhau.
- Khi mạng hồi phục, hệ thống phải xác định log nào được chấp nhận và loại bỏ hoặc xử lý phần ghi không hợp lệ.

Trong giao thức consensus đúng, một phía không có quorum thường không được commit ghi mới theo cùng semantics. Nhưng ứng dụng, cache, queue hoặc external side effect bên ngoài consensus vẫn có thể tiếp tục hoạt động và tạo conflict. Vì vậy phải kiểm tra toàn bộ đường đi nghiệp vụ, không chỉ trạng thái leader của database.

## 3. Đánh đổi consistency và availability khi có partition

Khi mạng bị phân vùng, một hệ thống phân tán phải quyết định nhóm nào được phép tiếp tục phục vụ và mức nhất quán nào được bảo đảm. Định lý CAP mô tả rằng khi partition xảy ra, hệ thống phải đánh đổi giữa việc trả lời request (availability) và bảo đảm consistency theo định nghĩa của mô hình CAP.

Cần hiểu đúng phạm vi:
- **Consistency trong CAP** thường nói tới linearizability của các thao tác đọc/ghi trong mô hình được xét, không đồng nghĩa với mọi dạng consistency trong hệ thống.
- **Availability trong CAP** là mọi request tới node không lỗi đều nhận được response hợp lệ trong thời gian hữu hạn, theo định nghĩa hình thức.
- **Partition tolerance** là khả năng tiếp tục hoạt động trong điều kiện thông điệp giữa node có thể bị mất hoặc trì hoãn tùy ý.

Trong thực tế, nhiều hệ thống chọn consistency mạnh cho một số operation và chấp nhận degraded/available cho các operation khác. Cũng có hệ thống cho phép ghi cục bộ khi mất liên lạc rồi hợp nhất sau. Mỗi lựa chọn có hệ quả dữ liệu và phải được công bố rõ.

### Hành vi có thể chọn

| Chính sách | Khi partition | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|---|
| Quorum/consistency ưu tiên | Chỉ phía có quorum tiếp tục commit | Tránh hai lịch sử ghi được chấp nhận | Phía thiểu số có thể từ chối ghi hoặc đọc mới nhất |
| Leader-only | Chỉ leader hợp lệ được ghi | Quyền ghi rõ ràng | Cần bầu leader và fencing đúng |
| Read-only degraded | Cho phép đọc dữ liệu cục bộ, chặn ghi | Giữ một phần khả năng phục vụ | Dữ liệu đọc có thể stale |
| Multi-writer | Nhiều phía tiếp tục nhận ghi | Availability cao hơn trong partition | Cần conflict resolution và semantics nghiệp vụ |
| Fail closed | Từ chối operation không thể bảo đảm | Bảo vệ invariant | Giảm availability |
| Fail open có giới hạn | Cho phép operation rủi ro thấp hoặc lưu tạm | Duy trì một số chức năng | Có thể cần merge, compensation hoặc reconciliation |

Không có chính sách duy nhất phù hợp cho mọi dữ liệu. Một chức năng hiển thị nội dung có thể chấp nhận eventual consistency; một thao tác chuyển tiền hoặc trừ tồn kho có thể cần từ chối nếu không thể xác minh quyền ghi duy nhất.

## 4. Xác định consistency contract cho từng operation

Trước khi thử partition, cần viết rõ contract của operation. Một service có thể có nhiều loại thao tác với yêu cầu khác nhau.

Ví dụ:
- Đọc hồ sơ người dùng có thể chấp nhận dữ liệu trễ vài giây.
- Cập nhật tên hiển thị có thể cho phép ghi offline rồi đồng bộ.
- Trừ tồn kho cần ngăn oversell.
- Ghi ledger cần bảo đảm không nhân đôi debit/credit.
- Tạo đơn hàng cần có định danh idempotent và trạng thái cuối rõ.
- Cập nhật trạng thái workflow cần kiểm tra version hoặc transition.

### Contract cần mô tả

- Operation có được phép đọc khi partition không?
- Đọc từ replica cục bộ hay cần đọc mới nhất?
- Có được phép ghi ở phía không có quorum không?
- Nếu ghi cục bộ được chấp nhận, nó là provisional hay đã commit?
- Khi nào caller được thông báo success?
- Caller có thể retry bằng khóa nào?
- Conflict được phát hiện và giải quyết ra sao?
- Có operation nào phải từ chối để bảo vệ invariant?
- Thời gian hội tụ mục tiêu là bao lâu?
- Dữ liệu nào được phép mất theo RPO?

Contract cần được kiểm thử ở cấp API và trạng thái lưu trữ. Không để HTTP 200 che giấu việc ghi chỉ được giữ tạm ở memory hoặc chưa được replication theo mức bảo đảm đã cam kết.

## 5. Quorum và quyền ghi trong cụm replica

Quorum là số phiếu hoặc số node tối thiểu cần thiết để một quyết định được chấp nhận. Trong hệ thống consensus, quorum giúp các nhóm node có giao nhau về thành viên, nhờ đó tránh hai nhóm độc lập cùng commit các lịch sử xung đột theo cùng một epoch/term.

Với cụm có \(N\) node và quorum đa số đơn giản:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Ví dụ, cụm ba node cần hai phiếu; cụm năm node cần ba phiếu. Công thức này minh họa majority quorum; cấu hình thực tế có thể dùng weighted quorum, joint consensus hoặc cơ chế khác.

### Quorum không tự giải quyết mọi conflict

Quorum bảo vệ quyết định của giao thức trong phạm vi replication/consensus. Nó không tự bảo vệ:
- Side effect gọi tới hệ thống ngoài.
- Cache ghi độc lập.
- Hai service cùng cập nhật một business entity mà không có version check.
- Multi-region store dùng multi-writer semantics.
- File hoặc object được ghi ngoài transaction.
- Client retry sau timeout mà không có idempotency.

Phải xác định rõ đâu là nguồn có thẩm quyền cho từng loại dữ liệu.

### Kiểm thử quorum

- Tách một node khỏi phần còn lại.
- Tách nhóm thiểu số khỏi quorum.
- Tách leader khỏi đa số.
- Làm mất kết nối giữa các follower.
- Khôi phục mạng theo từng bước.
- Quan sát bầu leader, term/epoch và commit index.
- Xác minh phía không có quorum không commit ghi trái contract.
- Xác minh client không nhận success giả cho ghi chưa commit.

Nếu cụm vẫn nhận ghi ở phía thiểu số, cần xác định đó là thiết kế multi-writer hay lỗi fencing/quorum.

## 6. Ngăn split brain bằng leader lease và fencing

Split brain xảy ra khi hai node hoặc hai nhóm cùng tin rằng mình có quyền điều phối hoặc ghi vào cùng một tài nguyên. Điều này có thể tạo hai lịch sử cập nhật khác nhau.

### Nguyên nhân thường gặp

- Leader cũ không nhận heartbeat nhưng vẫn tiếp tục chạy.
- Node mới được bầu leader mà không vô hiệu hóa quyền của leader cũ.
- Lease hết hạn theo đồng hồ không đồng bộ.
- Client cache địa chỉ leader cũ.
- Proxy hoặc service discovery cập nhật chậm.
- Một external system vẫn chấp nhận command từ leader cũ.
- Failover script promote replica nhưng không fencing primary cũ.

### Fencing token

Fencing token là giá trị đơn điệu tăng hoặc generation được cấp cho mỗi quyền sở hữu mới. Tài nguyên được bảo vệ chỉ chấp nhận thao tác từ token hợp lệ mới nhất. Khi leader cũ quay lại với token cũ, thao tác bị từ chối.

Ví dụ:
- Leader A có token 41.
- A bị cô lập và leader B được cấp token 42.
- Storage chỉ chấp nhận token 42 trở lên.
- A gửi ghi với token 41 sau khi mạng hồi phục.
- Storage từ chối ghi của A.

Fencing chỉ hiệu quả nếu mọi đường ghi tới tài nguyên đều kiểm tra token hoặc có cơ chế tương đương. Chỉ đặt lease trong ứng dụng mà downstream không xác thực lease không đủ để ngăn stale leader tạo side effect.

### Kiểm thử stale leader

1. Ghi nhận leader hiện tại và token/epoch.
2. Cô lập leader khỏi quorum nhưng giữ process chạy.
3. Xác minh nhóm còn lại bầu leader mới.
4. Thử gửi lệnh ghi từ leader cũ.
5. Xác minh storage hoặc service đích từ chối token cũ.
6. Khôi phục mạng.
7. Xác minh node cũ đồng bộ trạng thái và không tự nhận lại quyền ghi.
8. Kiểm tra log và audit trail cho mọi lần promote/fence.

## 7. Nhận diện conflict khi nhiều phía cùng cập nhật

Conflict xảy ra khi hai hoặc nhiều cập nhật không thể được áp dụng đồng thời theo quy tắc dữ liệu hoặc nghiệp vụ. Không phải mọi concurrent update đều là conflict; nếu chúng thay đổi các trường độc lập hoặc được phép cộng dồn, có thể hợp nhất tự động.

Ví dụ:
- Hai region cùng cập nhật địa chỉ giao hàng của một đơn.
- Hai replica cùng trừ số lượng tồn kho từ cùng một giá trị ban đầu.
- Một node đổi trạng thái đơn sang CANCELLED, node khác đổi sang SHIPPED.
- Hai client chỉnh sửa cùng một tài liệu.
- Một event cũ đến muộn và ghi đè giá trị mới hơn.

### Phân loại conflict

- **Write-write conflict:** hai ghi cạnh tranh trên cùng dữ liệu.
- **Lost update:** một cập nhật bị ghi đè mà không được phát hiện.
- **Concurrent version conflict:** hai phiên bản cùng xuất phát từ một ancestor nhưng có thay đổi khác nhau.
- **Semantic conflict:** các thay đổi riêng lẻ hợp lệ về cấu trúc nhưng không thể cùng đúng về nghiệp vụ.
- **Duplicate effect:** cùng một logical command tạo nhiều side effect.
- **Ordering conflict:** cập nhật đến sai thứ tự và làm trạng thái lùi.

Phân loại giúp chọn cơ chế xử lý. Last-write-wins có thể giải quyết một số field dạng preference nhưng không an toàn cho số dư, tồn kho hoặc trạng thái workflow nếu không có contract phù hợp.

## 8. Dùng version, revision và vector clock để phát hiện quan hệ cập nhật

Một giá trị dữ liệu đơn lẻ không cho biết hai cập nhật có quan hệ nhân quả hay xảy ra đồng thời. Version và causal metadata giúp phân biệt.

### Monotonic version

Mỗi lần cập nhật một aggregate, tăng version. Client gửi version đã đọc; server chỉ chấp nhận update nếu version hiện tại vẫn khớp.

Ví dụ:

~~~text
Client A đọc version 7
Client B đọc version 7
Client A ghi version 8 -> accepted
Client B ghi dựa trên version 7 -> conflict
~~~

Cơ chế optimistic concurrency control ngăn B âm thầm ghi đè A. Ứng dụng có thể yêu cầu B đọc lại và merge thay đổi.

Version đơn giản phù hợp khi có một nguồn cấp version có thẩm quyền. Trong multi-writer, mỗi phía có thể tạo version cục bộ không thể so sánh trực tiếp nếu không có metadata bổ sung.

### Vector clock

Vector clock lưu bộ đếm theo node/replica để mô tả quan hệ nhân quả. Hai vector có thể cho biết:
- Một phiên bản xảy ra trước phiên bản kia.
- Hai phiên bản có quan hệ nhân quả.
- Hai phiên bản concurrent, không thể sắp xếp theo quan hệ nhân quả.

Ví dụ minh họa:

| Replica | Version A | Version B | Diễn giải |
|---|---|---|---|
| East | (3, 1) | (4, 1) | B có thể là hậu duệ của A |
| West | (2, 2) | (3, 2) | B có thể là hậu duệ của A |
| East/West | (4, 1) | (3, 2) | Hai vector không trội nhau; có thể concurrent |

Vector clock có thể phát hiện concurrent version nhưng không tự quyết định giá trị nghiệp vụ nào đúng. Hệ thống vẫn cần merge policy.

### Hạn chế và chi phí

- Metadata tăng theo số replica hoặc writer.
- Replica membership thay đổi cần xử lý.
- Cắt gọn vector có thể làm mất độ chính xác causal.
- Client hoặc service phải giữ metadata qua read/write.
- Không thể thay thế invariant nghiệp vụ.

Dùng vector clock khi cần phát hiện quan hệ causal trong multi-writer; dùng revision đơn giản khi có một nguồn version đáng tin cậy và contract chỉ cần optimistic concurrency.

## 9. Các chiến lược giải quyết conflict

Chọn chiến lược dựa trên semantics dữ liệu. Không dùng một thuật toán cho mọi loại record.

### Last-write-wins (LWW)

LWW chọn cập nhật có timestamp hoặc version được coi là mới nhất. Cách này đơn giản cho dữ liệu có thể ghi đè, chẳng hạn một số preference hoặc trạng thái hiển thị.

Rủi ro:
- Đồng hồ node lệch.
- Hai ghi có timestamp giống nhau.
- Một ghi thực sự mới hơn nhưng timestamp nhỏ hơn.
- Một cập nhật hợp lệ bị loại bỏ mà không có audit.
- Semantic conflict không thể giải quyết chỉ bằng thời gian.

Nếu dùng LWW, cần quy định clock source, tie-breaker, timestamp semantics và cách phát hiện clock skew. Không dùng timestamp wall-clock làm thứ tự tuyệt đối cho giao dịch quan trọng nếu không có cơ chế bảo đảm.

### Application-level merge

Ứng dụng hiểu ý nghĩa dữ liệu và hợp nhất theo quy tắc nghiệp vụ. Ví dụ:
- Hợp nhất danh sách tag bằng union.
- Giữ cả hai chỉnh sửa để người dùng chọn.
- Cộng dồn delta thay vì ghi giá trị tuyệt đối.
- Từ chối chuyển trạng thái không hợp lệ.
- Tạo workflow bù trừ khi hai hành động không thể cùng tồn tại.

Đây thường là cách phù hợp hơn cho dữ liệu có semantics phức tạp, nhưng cần kiểm thử đầy đủ và có thể cần can thiệp người dùng.

### CRDT

Conflict-free Replicated Data Type (CRDT) là cấu trúc dữ liệu được thiết kế để các cập nhật có thể hợp nhất theo phép toán thỏa điều kiện cần thiết để replica hội tụ, thường không cần một thứ tự toàn cục cho mọi update.

Ví dụ:
- G-counter cho bộ đếm chỉ tăng.
- PN-counter cho tăng/giảm với cấu trúc thành phần phù hợp.
- OR-set hoặc add-wins/remove-wins set cho tập hợp.
- Một số map/register có quy tắc chọn giá trị.

CRDT không phải giải pháp tự động cho mọi dữ liệu. Một counter tồn kho cho phép âm có thể hội tụ nhưng vi phạm nghiệp vụ. Một set có thể hội tụ nhưng không giải quyết được quy tắc “chỉ một người được giữ chỗ”. Chọn CRDT phải dựa trên invariant và semantics thao tác.

### Manual resolution/quarantine

Với conflict có tác động cao hoặc không thể merge an toàn, có thể giữ các phiên bản, đưa record vào trạng thái conflict và yêu cầu xử lý có kiểm soát. Cần có owner, SLA xử lý, audit trail và cơ chế ngăn record conflict tiếp tục ảnh hưởng tới nghiệp vụ.

### So sánh chiến lược

| Chiến lược | Phù hợp | Rủi ro cần kiểm tra |
|---|---|---|
| LWW | Giá trị ghi đè có thể chấp nhận | Clock skew, lost update |
| Optimistic concurrency | Một nguồn version có thẩm quyền | Caller phải xử lý conflict/retry |
| Application merge | Có quy tắc nghiệp vụ rõ | Merge sai invariant |
| CRDT | Operation có tính hợp nhất được thiết kế trước | Chọn sai kiểu dữ liệu, metadata growth |
| Manual/quarantine | Conflict nhạy cảm hoặc không thể tự động giải quyết | Backlog conflict và thời gian xử lý |

## 10. Conflict resolution phải giữ invariant nghiệp vụ

Một thuật toán merge có thể làm replica hội tụ nhưng vẫn tạo dữ liệu sai. Ví dụ, hai region cùng đọc tồn kho 1 và mỗi phía bán một đơn vị khi partition. Sau merge, số lượng có thể là -1 hoặc hai đơn đều được xác nhận dù chỉ có một đơn vị.

Cần kiểm tra invariant trước và sau merge:
- Số dư không âm nếu nghiệp vụ yêu cầu.
- Không có hai chủ sở hữu cho cùng một tài nguyên độc quyền.
- Chuyển trạng thái chỉ theo transition hợp lệ.
- Tổng debit và credit cân bằng.
- Reservation không vượt capacity.
- Mỗi logical command có tối đa một effect.
- Version không giảm.
- Tham chiếu dữ liệu không bị orphan.
- Quan hệ parent-child vẫn đúng.

### Phân biệt convergence và correctness

- **Convergence:** các replica cuối cùng có cùng trạng thái theo thuật toán.
- **Correctness:** trạng thái đó thỏa contract và invariant nghiệp vụ.

Một hệ thống có thể hội tụ rất nhanh về một trạng thái sai. Báo cáo cần xác minh cả hai.

## 11. Reconciliation sau khi mạng hồi phục

Reconciliation là quá trình so sánh và hòa giải trạng thái giữa các replica hoặc nguồn dữ liệu sau partition. Mục tiêu là phát hiện phần dữ liệu thiếu, trùng, xung đột hoặc không thể tự động hợp nhất.

### Các bước cơ bản

1. Xác định replica, region và khoảng thời gian bị partition.
2. Ghi lại watermark, log position, epoch và version ở từng phía.
3. Thu thập các event/update phát sinh trong cửa sổ phân vùng.
4. So sánh ID, version và causal metadata.
5. Phân loại update thành duplicate, ancestor/descendant, concurrent hoặc invalid.
6. Áp dụng merge policy đã định.
7. Đưa conflict không tự động giải quyết vào quarantine.
8. Xác minh invariant và trạng thái nghiệp vụ.
9. Đo lag và thời gian hội tụ.
10. Lưu báo cáo reconciliation và bằng chứng trước/sau.

### Không chỉ so sánh row count

Hai replica có cùng số lượng bản ghi nhưng có thể chứa giá trị khác nhau. Reconciliation nên kết hợp:
- Primary key/record ID.
- Version hoặc sequence.
- Hash/checksum theo partition.
- Event ID và transaction ID.
- Business invariant.
- Aggregate totals.
- Tombstone và delete marker.
- Trạng thái conflict/quarantine.

Hash chỉ giúp phát hiện khác biệt; nó không tự giải thích cách merge đúng.

### Tombstone và delete conflict

Nếu một replica xóa record trong khi replica khác cập nhật record đó, hệ thống cần quy tắc delete/update conflict. Xóa vật lý ngay có thể làm mất thông tin cần để nhận diện bản ghi đã bị xóa. Tombstone giữ dấu vết xóa trong một thời gian hoặc theo semantics của datastore.

Cần kiểm thử:
- Delete được replicate tới mọi phía.
- Update cũ đến sau delete.
- Tombstone hết hạn trong khi replica còn offline.
- Rejoin replica cũ có làm record đã xóa sống lại không.
- Cleanup tombstone có an toàn với replication lag và backup restore không.

## 12. Failover, failback và tái gia nhập cụm

Failover chuyển quyền phục vụ từ node/region gặp lỗi sang node/region khác. Failback đưa hệ thống trở lại topology hoặc primary dự kiến sau khi sự cố được giải quyết. Cả hai cần kiểm tra fencing, replication state và consistency.

### Failover

Trước khi promote node mới:
- Xác định primary cũ có còn quyền ghi không.
- Fencing hoặc revoke quyền của primary cũ.
- Kiểm tra replica mới có dữ liệu đủ mới theo policy.
- Xác định log position/commit index.
- Công bố endpoint mới và cập nhật routing.
- Đo thời gian gián đoạn và request lỗi.
- Kiểm tra client retry/idempotency.

Không promote một replica chỉ vì health check thành công. Cần biết nó đã nhận tới log position nào và dữ liệu nào có thể mất theo RPO.

### Failback

Khi primary cũ quay lại:
- Không cho node cũ tự nhận quyền primary.
- Đồng bộ lại từ nguồn có thẩm quyền.
- Xử lý dữ liệu cục bộ phát sinh trong partition.
- Xác minh epoch/fencing token.
- Chờ replica catch up.
- Thực hiện chuyển primary có kế hoạch nếu cần.
- Theo dõi routing, replication lag và error rate sau chuyển đổi.

Failback không phải đơn giản bật lại node cũ. Nếu nó chứa lịch sử ghi không được chấp nhận, phải cách ly hoặc loại bỏ theo quy trình có kiểm soát sau khi lưu bằng chứng.

## 13. Đo RPO, RTO và thời gian hội tụ

Khôi phục sau partition cần nhiều mốc thời gian và dữ liệu. Không dùng một chỉ số “recovery time” chung cho mọi mục tiêu.

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục chức năng đã định.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường diễn đạt bằng khoảng thời gian hoặc điểm dữ liệu.
- **Failover time:** thời gian chuyển sang node/region phục vụ.
- **Replication lag:** độ trễ cập nhật giữa primary và replica.
- **Convergence time:** thời gian để các replica hội tụ theo consistency contract sau khi liên lạc được khôi phục.
- **Conflict resolution time:** thời gian phát hiện và xử lý conflict.
- **Backlog drain time:** thời gian xử lý các event/task tồn đọng sau partition.

### Timeline cần ghi

- T0: partition bắt đầu.
- T1: hệ thống phát hiện partition.
- T2: quorum/leader hoặc policy degraded được kích hoạt.
- T3: failover hoàn tất hoặc operation bị hạn chế.
- T4: mạng bắt đầu hồi phục.
- T5: node được phép tái gia nhập.
- T6: replication catch-up đạt watermark mục tiêu.
- T7: conflict resolution hoàn tất.
- T8: invariant và reconciliation được xác minh.
- T9: service trở lại trạng thái bình thường.

RTO có thể được đo tới thời điểm chức năng quan trọng hoạt động trở lại, trong khi convergence time vẫn tiếp tục. RPO phải được xác minh bằng event/transaction thực tế bị mất hoặc được giữ, không suy ra chỉ từ replication lag metric.

### Kiểm tra dữ liệu theo RPO

- Tạo tập transaction có ID và timestamp/sequence.
- Ghi nhận các transaction được caller xác nhận.
- Gây partition và failover.
- Sau recovery, đối chiếu tập transaction đã xác nhận với dữ liệu bền vững.
- Xác định transaction nào bị mất, trùng hoặc unresolved.
- Tính điểm dữ liệu phục hồi thực tế.
- So sánh với RPO đã định.

Nếu caller nhận success cho một ghi nhưng dữ liệu đó mất sau failover, cần xem xét semantics durability/ack policy; không chỉ báo cáo thời gian failover đạt RTO.

## 14. Thiết kế ma trận fault injection cho network partition

Không nên chỉ kiểm tra một kiểu ngắt kết nối. Partition có nhiều hình dạng và ảnh hưởng khác nhau theo topology.

| Kịch bản | Cách tạo điều kiện | Điều cần xác minh |
|---|---|---|
| Leader bị cô lập | Chặn leader với quorum nhưng giữ process chạy | Leader mới được bầu; stale leader bị fence |
| Nhóm thiểu số bị tách | Cô lập một node khỏi majority | Không commit ghi trái consistency contract |
| Chia cụm thành hai nhóm | Chặn liên lạc giữa hai failure domain | Không split brain ngoài policy |
| Một chiều | Chặn response hoặc request theo một hướng | Timeout và quyền ghi được xử lý đúng |
| Packet loss | Drop một tỷ lệ gói | Retry không tạo duplicate hoặc overload |
| Latency cao | Thêm delay vượt timeout | Kết quả operation unknown được xử lý an toàn |
| Connection flap | Ngắt/mở liên tục | Không bầu leader hoặc failover liên tục ngoài ngưỡng |
| Region isolation | Cắt kết nối giữa region | Multi-region policy và write ownership đúng |
| Control plane loss | Chặn control plane nhưng giữ data plane | Node không tự nhận quyền không hợp lệ |
| Data replication delay | Làm chậm replication | Read/write consistency và RPO đúng |
| Recovery từng phần | Mở lại một số link trước | Rejoin và catch-up không làm bẩn dữ liệu |
| Stale replica rejoin | Cho node cũ quay lại sau thời gian dài | Snapshot/log catch-up và fencing đúng |
| Concurrent writes | Cho phép ghi ở các phía theo thiết kế | Conflict detection và merge giữ invariant |
| Delete/update race | Xóa ở một phía, update ở phía khác | Tombstone và conflict policy đúng |

### Kịch bản mẫu: partition giữa hai region

**ID:** DIST-PARTITION-REGION-01

**Mục tiêu:** xác minh hai region không tạo trạng thái nghiệp vụ sai khi mất liên lạc và có thể hội tụ sau recovery.

**Tiền điều kiện:**
- Hai region có replica và routing rõ ràng.
- Consistency contract cho từng operation đã ghi.
- Mỗi logical operation có ID duy nhất.
- Có thể quan sát replication lag, version, conflict và failover.
- Có kill switch và stop condition.
- Dataset thử có manifest để đối soát.

**Thực hiện:**
1. Chạy workload baseline và ghi watermark ở hai region.
2. Cắt kết nối liên region theo fault rule đã định.
3. Gửi operation đọc/ghi tới từng region.
4. Kiểm tra operation nào được chấp nhận, từ chối hoặc đánh dấu provisional.
5. Tạo các cập nhật concurrent có khả năng conflict trong phạm vi test.
6. Theo dõi leader/quorum, retry, event log và client response.
7. Khôi phục kết nối theo từng bước.
8. Để hệ thống replication catch up và phát hiện conflict.
9. Chạy reconciliation và merge theo policy.
10. Xác minh invariant, unique operation và trạng thái cuối.
11. Thực hiện failback nếu nằm trong scope, rồi xác minh routing và quyền ghi.

**Tiêu chí đạt:**
- Không có hai primary cùng được chấp nhận ghi trái policy.
- Operation bị từ chối/provisional được phản hồi đúng contract.
- Không có acknowledged write bị mất ngoài RPO.
- Conflict được phát hiện và giải quyết hoặc quarantine.
- Không có duplicate side effect ngoài chính sách.
- Replica hội tụ trong thời gian mục tiêu.
- Invariant nghiệp vụ đúng sau merge.
- Stale node không ghi sau khi mất quyền.
- RTO, RPO và convergence time được đo bằng bằng chứng.

## 15. Quan sát và bằng chứng trong thí nghiệm

Cần quan sát network, consensus, replication, application và dữ liệu nghiệp vụ cùng lúc.

### Network signals

- Packet loss, RTT và retransmission.
- Connection reset/timeout.
- Link state và route change.
- Network policy/firewall rule.
- Tỷ lệ kết nối theo cặp node.
- Thời điểm fault có hiệu lực và được gỡ.

### Consensus/replication signals

- Leader/term/epoch.
- Vote và quorum availability.
- Commit index/log position.
- Replication lag.
- Snapshot/install progress.
- Rejected write do stale epoch/token.
- Rejoin và catch-up status.

### Application/data signals

- Request success/rejection và timeout.
- Idempotency/dedup hits.
- Conflict count/type.
- Version regression.
- Duplicate/missing logical operation.
- Reconciliation mismatch.
- Tombstone và delete resurrection.
- Queue backlog và oldest age.
- Business invariant violations.

### Correlation

Gắn Experiment ID, Run ID, Fault ID, Region, Node ID, transaction/event ID và trace context vào evidence. Không dùng các ID duy nhất làm metric label nếu gây cardinality cao; dùng log, trace và manifest cho truy vấn chi tiết.

Bảo đảm đồng hồ được đồng bộ hoặc ghi clock offset. Với phân tích causal ordering, timestamp wall-clock không đủ; ưu tiên sequence, term, version hoặc causal metadata của hệ thống.

## 16. Phân biệt lỗi được chấp nhận với lỗi không được phép

Trong partition, một số request có thể bị từ chối có chủ đích để bảo vệ consistency. Đó có thể là hành vi đúng. Ngược lại, response success không có nghĩa operation đã được commit bền vững theo contract.

Phân loại kết quả:
- **Rejected:** hệ thống từ chối rõ ràng trước khi nhận trách nhiệm xử lý.
- **Accepted/Provisional:** đã nhận nhưng chưa thể xác nhận trạng thái cuối theo contract.
- **Committed:** dữ liệu đã commit trong phạm vi durability được công bố.
- **Replicated:** dữ liệu đã được xác nhận trên số replica/quorum yêu cầu.
- **Conflict:** có nhiều cập nhật concurrent cần giải quyết.
- **Compensated:** operation được bù trừ theo workflow.
- **Unresolved:** chưa xác định được kết quả cuối.
- **Lost:** operation đã được xác nhận theo contract nhưng không còn sau recovery.
- **Duplicated:** một logical operation tạo nhiều business effect ngoài chính sách.

Báo cáo cần nêu rõ mỗi loại được tính vào SLI và RPO thế nào. Không gộp rejected và lost thành một error count; chúng có ý nghĩa khác nhau.

## 17. Điều kiện dừng và bảo vệ môi trường

Partition test có thể ảnh hưởng nhiều service phụ thuộc chung. Trước khi chạy cần:
- Xác định chính xác target node, subnet, region và rule.
- Xác nhận môi trường và dữ liệu thử.
- Ghi stop condition cho error ratio, queue age, data invariant và capacity.
- Chuẩn bị kill switch để gỡ fault.
- Xác minh người chịu trách nhiệm và cửa sổ thử.
- Có kế hoạch khôi phục route, policy và quyền ghi.
- Giữ telemetry độc lập với network path đang bị thử.

Dừng thí nghiệm nếu:
- Fault vượt ra ngoài target đã định.
- Không thể xác định leader hoặc quyền ghi an toàn.
- Có acknowledged data loss ngoài ngưỡng.
- Invariant quan trọng bị vi phạm.
- Queue hoặc resource vượt hard limit.
- Telemetry mất khiến không thể xác định trạng thái.
- Kill switch hoặc cleanup không hoạt động.

Không tiếp tục mở rộng fault khi đã có dấu hiệu mất kiểm soát. Giữ nguyên bằng chứng trước khi thực hiện recovery thủ công.

## 18. Tiêu chí đạt/rớt tổng hợp

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Write ownership | Một quyền ghi hợp lệ theo consistency contract | Split brain hoặc stale writer được chấp nhận |
| Consistency | Đọc/ghi tuân theo semantics đã công bố | Response success trái contract |
| Durability | Acknowledged write được giữ trong giới hạn RPO | Ghi đã xác nhận bị mất ngoài RPO |
| Conflict detection | Concurrent update được phát hiện | Lost update hoặc conflict bị bỏ qua |
| Conflict resolution | Merge giữ invariant hoặc conflict được quarantine | Hội tụ về trạng thái nghiệp vụ sai |
| Deduplication | Retry/replay không tạo effect trùng | Duplicate business effect |
| Recovery | Replica catch-up và routing hoàn tất trong deadline | Node rejoin với dữ liệu stale không được kiểm soát |
| Failback | Quyền ghi và topology được chuyển an toàn | Primary cũ ghi song song hoặc dữ liệu bị ghi đè |
| Observability | Timeline và data lineage đầy đủ | Không thể truy nguyên operation hoặc conflict |
| RTO/RPO | Đo được và nằm trong mục tiêu | Vượt mục tiêu hoặc thiếu bằng chứng |

Acceptance criteria phải được chốt trước run. Nếu thay đổi policy hoặc merge rule trong lúc thử, ghi version mới và không gộp kết quả trước/sau như cùng một cấu hình.

## 19. Những sai lầm thường gặp

**Coi mạng hồi phục là dữ liệu đã hội tụ.** Replica có thể còn lag hoặc conflict. Chờ watermark và reconciliation hoàn tất.

**Chỉ kiểm tra ping.** ICMP thành công không chứng minh ứng dụng, quorum hoặc replication hoạt động. Kiểm tra operation thực tế.

**Cho cả hai phía ghi mà không có conflict policy.** Có thể tạo lost update hoặc side effect trùng. Xác định ownership, version và merge semantics.

**Tin rằng quorum bảo vệ mọi side effect.** External API, cache hoặc service khác có thể nằm ngoài consensus. Kiểm tra từng boundary.

**Không fence leader cũ.** Node stale có thể tiếp tục ghi khi mạng hồi phục. Dùng epoch/fencing token ở tài nguyên đích.

**Dùng timestamp làm thứ tự tuyệt đối.** Clock skew có thể làm LWW chọn sai. Dùng version/causal metadata hoặc quy tắc tie-breaker được xác định.

**Dùng LWW cho dữ liệu không thể ghi đè.** Số dư hoặc tồn kho cần invariant nghiệp vụ. Dùng transaction, reservation hoặc merge theo domain.

**Gộp convergence với correctness.** Replica giống nhau vẫn có thể cùng chứa dữ liệu sai. Kiểm tra invariant độc lập.

**Xóa tombstone quá sớm.** Replica cũ có thể làm record đã xóa sống lại. Retention phải bao phủ thời gian offline và replay.

**Failback ngay khi node cũ online.** Node có thể mang log cũ và quyền ghi cũ. Rebuild/catch-up và fencing trước khi tái nhận traffic.

**Không đối soát acknowledged write.** Metric replication lag không chứng minh từng transaction đã tồn tại sau recovery. Đối chiếu ID-level.

**Không đo convergence time.** RTO có thể đạt nhưng conflict backlog vẫn tồn tại. Báo riêng thời gian phục vụ, catch-up và reconciliation.

## 20. Checklist kiểm thử khôi phục sau partition

### Trước thí nghiệm

- [ ] Consistency contract được định nghĩa theo operation.
- [ ] Failure domain, topology và replication mode được ghi.
- [ ] Quorum, leader election và write ownership được xác định.
- [ ] Fencing/epoch có hiệu lực tại mọi đường ghi quan trọng.
- [ ] Event ID, transaction ID và version có thể truy nguyên.
- [ ] Conflict policy phù hợp invariant nghiệp vụ.
- [ ] RPO, RTO và convergence target được định nghĩa.
- [ ] Dataset và baseline có nguồn đối soát độc lập.
- [ ] Fault target, stop condition và kill switch được xác minh.

### Trong partition

- [ ] Thử hai chiều, một chiều, latency, loss và connection flap.
- [ ] Quan sát quorum, leader, epoch và replication log.
- [ ] Xác minh phía thiểu số không ghi trái contract.
- [ ] Thử concurrent write và stale client.
- [ ] Kiểm tra timeout, retry và idempotency.
- [ ] Ghi operation accepted, rejected, provisional và unresolved.
- [ ] Theo dõi conflict, version và business invariant.

### Sau khi mạng hồi phục

- [ ] Fencing stale leader trước khi tái nhận ghi.
- [ ] Replica catch-up tới watermark yêu cầu.
- [ ] Conflict được phân loại và giải quyết theo policy.
- [ ] Tombstone/delete không bị resurrect ngoài quy tắc.
- [ ] Reconciliation theo ID, version, checksum và invariant hoàn tất.
- [ ] Không có acknowledged write bị mất ngoài RPO.
- [ ] Không có duplicate business effect.
- [ ] Failback và routing được xác minh nếu nằm trong scope.
- [ ] RTO, RPO, failover, convergence và drain time được báo riêng.
- [ ] Evidence có Experiment ID, Run ID, Fault ID và timeline.

Khôi phục sau phân vùng mạng đòi hỏi nhiều hơn việc mở lại kết nối giữa các node. Hệ thống phải xác định đúng quyền ghi, ngăn stale leader, phát hiện các cập nhật concurrent, giải quyết conflict theo semantics nghiệp vụ và đối soát dữ liệu sau khi replica hội tụ. Khi consistency contract, fencing, versioning, merge policy và RPO/RTO được kiểm thử bằng fault injection có kiểm soát, nhóm có thể chứng minh quá trình failover và failback không âm thầm làm mất hoặc làm sai dữ liệu.
