# Chuyển đổi từng bước từ mã hiện có sang đặc tả có hợp đồng

Một hệ thống đang chạy thường đã chứa nhiều quy tắc nghiệp vụ trong vòng lặp, câu lệnh if/else, SQL ghép động, callback, job nền và cấu hình rải rác. Khi muốn chuyển sang lập trình khai báo, nhóm phát triển có thể muốn gom các quy tắc đó thành query, predicate, constraint, DSL hoặc desired state. Việc thay toàn bộ một lần thường rủi ro: hành vi cũ có thể chưa được hiểu đầy đủ, dữ liệu thực tế có ngoại lệ, và nhiều hệ thống khác đang phụ thuộc vào những chi tiết chưa từng được ghi thành hợp đồng.

Một lộ trình an toàn bắt đầu bằng việc làm rõ hành vi hiện tại, xác định ranh giới có thể thay thế, viết hợp đồng cho đầu vào và đầu ra, rồi chuyển từng phần nhỏ. Mỗi phần mới được kiểm tra trên cùng dữ liệu với phần cũ, quan sát trong môi trường thực tế và chỉ nhận trách nhiệm chính sau khi đạt điều kiện chuyển đổi. Phần cũ được giữ làm đường lui trong khoảng thời gian đã định, sau đó mới loại bỏ khi bằng chứng cho thấy không còn consumer phụ thuộc.

Bài viết trình bày cách chuyển đổi từng bước từ mã hiện có sang đặc tả có hợp đồng. Ta đi từ characterization test và invariant, qua việc tách logic thuần khỏi side effects, tạo adapter và anti-corruption layer, chạy song song để so sánh, chuyển traffic theo từng nhóm, quản lý phiên bản hợp đồng, xử lý schema và rollback, rồi đưa quy trình vào quản trị vận hành. Các ví dụ liên hệ SQL, Java Stream, logic/constraint, DSL và desired-state configuration trong cùng một phương pháp tiến hóa.

## 1. Vì sao không nên thay toàn bộ một lần?

Mã cũ thường chứa kiến thức nghiệp vụ chưa được tài liệu hóa. Một nhánh điều kiện có thể tồn tại để xử lý dữ liệu lịch sử; thứ tự gọi dịch vụ có thể bảo đảm một side effect; một câu SQL có thể dựa vào collation hoặc trigger của database. Nếu viết lại theo cách khai báo mà không phát hiện các chi tiết đó, hệ thống mới có thể trông đơn giản hơn nhưng tạo ra hành vi khác.

Chuyển đổi từng bước giúp:

- giới hạn phạm vi ảnh hưởng của mỗi thay đổi;
- xác minh từng hợp đồng bằng dữ liệu thực tế;
- giữ khả năng quay lại phiên bản đã biết;
- tìm được chính xác bước gây sai lệch;
- chia migration thành các phần có thể review và đo lường;
- cho phép nhóm vận hành học cách quan sát engine mới trước khi tăng tải.

### 1.1. Mục tiêu là thay đổi cách biểu đạt, đồng thời giữ hợp đồng

Mã tuần tự mô tả các bước thực hiện. Đặc tả khai báo mô tả điều kiện, kết quả hoặc trạng thái mong muốn. Khi thay cách biểu đạt, điều cần giữ là hành vi công khai của hệ thống: kết quả, lỗi, quyền truy cập, tác động dữ liệu, thứ tự được cam kết và thời điểm hiệu lực.

### 1.2. Không phải mọi mã cũ đều cần chuyển thành DSL

Một đoạn xử lý tuần tự có thể phù hợp hơn nếu nó điều phối side effect, quản lý giao dịch hoặc thực hiện thao tác phụ thuộc thứ tự. Có thể giữ phần điều phối đó và chỉ chuyển phần quy tắc thuần sang predicate, query hay constraint. Chọn đúng ranh giới quan trọng hơn việc biến mọi thứ thành một ngôn ngữ khai báo.

## 2. Hợp đồng là điểm bắt đầu của migration

Một hợp đồng mô tả những gì consumer được phép gửi, những gì provider cam kết trả về và các điều kiện phải luôn đúng.

Một hợp đồng xử lý đơn hàng có thể gồm:

| Thành phần | Câu hỏi |
|---|---|
| Input contract | Field nào bắt buộc? Kiểu, đơn vị, miền giá trị và nullability là gì? |
| Precondition | Điều kiện nào phải đúng trước khi đánh giá? |
| Postcondition | Kết quả nào được cam kết nếu xử lý thành công? |
| Invariant | Điều gì phải luôn đúng trước và sau xử lý? |
| Error contract | Input sai, dependency lỗi hoặc không đủ dữ liệu được biểu diễn ra sao? |
| Effect contract | Có ghi database, phát event hoặc gọi dịch vụ nào? |
| Compatibility | Phiên bản consumer nào có thể dùng hợp đồng này? |

### 2.1. Precondition

Ví dụ: orderId không rỗng, currency được hỗ trợ và total không âm. Nếu precondition không thỏa, hệ thống phải từ chối theo một cách đã định nghĩa thay vì âm thầm sửa dữ liệu.

### 2.2. Postcondition

Ví dụ: nếu quyết định là APPROVED thì mọi điều kiện phê duyệt bắt buộc đều đã thỏa; nếu REJECTED thì kết quả chứa reason code phù hợp.

### 2.3. Invariant

Ví dụ: một orderId chỉ có một quyết định hiệu lực cho cùng policy version; tổng tiền trong currency xác định không được âm; event đã phát phải tham chiếu tới quyết định đã commit.

### 2.4. Hợp đồng không chỉ là chữ ký hàm

Kiểu Java hoặc schema JSON mô tả hình dạng dữ liệu nhưng chưa đủ để mô tả semantics. Hai field cùng kiểu BigDecimal vẫn có thể mang đơn vị khác nhau. Một timestamp có thể là event time hoặc processing time. Hợp đồng cần ghi những khác biệt có ý nghĩa nghiệp vụ.

## 3. Khảo sát hành vi cũ trước khi viết lại

Trước khi thay implementation, hãy thu thập hành vi đang được sử dụng. Đừng dựa duy nhất vào ý định mà người viết ban đầu nhớ được.

### 3.1. Tìm entry point và consumer

Xác định:

- API, job, message handler hoặc màn hình gọi logic;
- module nào tạo input;
- hệ thống nào đọc output;
- nơi ghi dữ liệu hoặc phát event;
- các retry, timeout và fallback hiện có;
- cấu hình có thể làm thay đổi nhánh xử lý.

Mục tiêu là biết ranh giới của hành vi, không phải đọc lại toàn bộ hệ thống.

### 3.2. Ghi lại hành vi có thể quan sát

Với mỗi tình huống, ghi input, output, lỗi, side effects và thứ tự quan trọng. Đặc biệt tìm các trường hợp đã được xử lý bằng workaround hoặc dữ liệu lịch sử.

### 3.3. Characterization tests

Characterization test ghi lại điều hệ thống hiện tại thực sự làm. Test này hữu ích khi chưa thể khẳng định hành vi cũ có đúng nghiệp vụ hay không.

~~~java
@Test
void recordsCurrentDecisionForBoundaryOrder() {
    Order order = new Order(
            "O-1042",
            new BigDecimal("100000.00"),
            Status.READY
    );

    Decision actual = legacyApprovalService.decide(order);

    assertEquals(Decision.APPROVED, actual);
}
~~~

Đây là ví dụ minh họa: expected ban đầu cần được lấy từ kết quả đã quan sát và xác nhận với owner trước khi xem nó là hợp đồng chính thức.

### 3.4. Phân biệt characterization với approval test

Characterization test giúp đóng băng hành vi hiện tại. Approval test hoặc contract test xác nhận hành vi được mong muốn. Nếu hành vi cũ sai, đừng biến nó thành chuẩn vĩnh viễn chỉ vì test đang pass. Ghi rõ trường hợp nào được giữ tương thích và trường hợp nào là sửa lỗi có chủ đích.

## 4. Chọn một lát cắt nhỏ có ranh giới rõ

Không chọn migration theo số dòng code. Chọn theo một quy tắc hoặc capability có:

- input xác định;
- output có thể kiểm tra;
- consumer có thể định danh;
- side effect có thể cô lập;
- phạm vi dữ liệu đủ nhỏ để so sánh;
- đường rollback thực tế.

Ví dụ, có thể chuyển quy tắc xác định đơn hàng đủ điều kiện sang một specification riêng trước khi chuyển thao tác ghi trạng thái và phát event.

### 4.1. Bắt đầu ở nơi ít phụ thuộc

Một phép tính thuần hoặc bộ lọc báo cáo thường dễ tách hơn một luồng thanh toán có nhiều giao dịch và side effect. Thành công ở lát cắt đầu giúp kiểm chứng kiến trúc adapter, logging và contract tests trước khi chuyển phần rủi ro cao.

### 4.2. Không chọn lát cắt chỉ vì nó trông đẹp

Một quy tắc nằm ở nhiều module có thể khó chuyển dù biểu thức ngắn. Ưu tiên ranh giới có thể kiểm soát và có người sở hữu rõ ràng.

## 5. Tách quyết định khỏi tác động phụ

Một bước quan trọng là phân biệt phần trả lời câu hỏi “nên làm gì?” với phần thực hiện hành động.

Ví dụ mã cũ:

~~~java
void approve(Order order) {
    if (order.total().compareTo(MIN_TOTAL) >= 0
            && order.status() == Status.READY) {
        repository.updateStatus(order.id(), Status.APPROVED);
        eventBus.publish(new OrderApproved(order.id()));
    }
}
~~~

Có thể tách thành hai phần:

~~~java
Decision decide(ApprovalPolicy policy, ApprovalFacts facts) {
    boolean eligible =
            facts.total().compareTo(policy.minimumTotal()) >= 0
            && policy.eligibleStatuses().contains(facts.status());

    return eligible ? Decision.APPROVED : Decision.REJECTED;
}
~~~

~~~java
void applyDecision(Order order, Decision decision) {
    if (decision == Decision.APPROVED) {
        repository.updateStatus(order.id(), Status.APPROVED);
        eventBus.publish(new OrderApproved(order.id()));
    }
}
~~~

Đoạn đầu là quyết định thuần nếu ApprovalFacts bất biến và không gọi I/O. Đoạn sau điều phối side effect. Có thể thay implementation của decide bằng specification khai báo mà không thay toàn bộ cơ chế commit.

### 5.1. Vì sao ranh giới này hữu ích?

- Có thể test quy tắc mà không cần database hoặc message broker.
- Có thể chạy old và new decision trên cùng snapshot.
- Có thể review policy riêng với transaction.
- Có thể giữ một nơi duy nhất thực hiện side effect.

### 5.2. Đừng biến dữ liệu mutable thành input ngầm

Nếu evaluator đọc trực tiếp entity đang được cập nhật đồng thời, cùng một specification có thể thấy các giá trị khác nhau giữa hai lần đọc. Tạo facts/snapshot bất biến hoặc transactionally consistent để quyết định dựa trên một context xác định.

## 6. Tạo specification có tên và có phiên bản

Một specification nên thể hiện rõ quy tắc, dữ liệu cần thiết và phiên bản chính sách.

~~~java
record ApprovalFacts(
        String orderId,
        BigDecimal total,
        Status status,
        String currency) {
}

record ApprovalPolicy(
        String version,
        BigDecimal minimumTotal,
        Set<Status> eligibleStatuses) {
}

record ApprovalResult(
        Decision decision,
        String policyVersion,
        String reasonCode) {
}
~~~

Một evaluator có thể nhận policy và facts:

~~~java
ApprovalResult evaluate(
        ApprovalPolicy policy,
        ApprovalFacts facts) {

    if (!policy.eligibleStatuses().contains(facts.status())) {
        return new ApprovalResult(
                Decision.REJECTED,
                policy.version(),
                "STATUS_NOT_ELIGIBLE"
        );
    }

    if (facts.total().compareTo(policy.minimumTotal()) < 0) {
        return new ApprovalResult(
                Decision.REJECTED,
                policy.version(),
                "BELOW_MINIMUM"
        );
    }

    return new ApprovalResult(
            Decision.APPROVED,
            policy.version(),
            "ELIGIBLE"
    );
}
~~~

Đây vẫn là implementation tuần tự của evaluator; policy đã được tách thành dữ liệu có cấu trúc. Bước tiếp theo có thể biểu diễn cùng policy bằng DSL, rule engine hoặc query mà không đổi contract của consumer.

### 6.1. Đặt tên cho policy

Tên policy nên phản ánh mục đích nghiệp vụ, ví dụ OrderApprovalPolicy, thay vì tên kỹ thuật như RuleSet2. Tên và version giúp log, audit và incident report chỉ ra quyết định được tạo theo quy tắc nào.

### 6.2. Phân biệt policy với facts

Facts mô tả đối tượng đang được đánh giá. Policy mô tả quy tắc áp dụng. Trộn hai phần này làm khó tái sử dụng, khó audit và khó chạy lại quyết định lịch sử.

## 7. Chuyển từng loại logic sang biểu diễn phù hợp

Không có một biểu diễn khai báo duy nhất cho mọi vấn đề. Chọn theo hình dạng của quy tắc và semantics cần bảo toàn.

| Logic hiện có | Biểu diễn có thể phù hợp | Lưu ý khi chuyển |
|---|---|---|
| Lọc và tổng hợp dữ liệu | SQL/query specification | NULL, duplicate, ordering, transaction isolation |
| Biến đổi collection | Java Stream hoặc functional pipeline | Encounter order, laziness, parallelism, side effects |
| Quy tắc suy luận | Logic/rule engine | Priority, conflict resolution, termination |
| Bài toán thỏa điều kiện | Constraint model | Domain, objective, timeout, selected solution |
| Điều kiện cấu hình theo nghiệp vụ | DSL có grammar và type checking | Version, validation, error location, permissions |
| Trạng thái hạ tầng hoặc workflow | Desired-state specification | Reconcile, drift, idempotency, eventual convergence |

### 7.1. SQL: đưa truy vấn về hợp đồng dữ liệu

Khi chuyển vòng lặp lọc dữ liệu sang SQL, xác định rõ:

- bảng và field nguồn;
- join key;
- nullability;
- bag/set semantics;
- ORDER BY nếu thứ tự cần được bảo đảm;
- transaction và isolation level;
- parameter binding;
- quyền truy cập.

Đừng chuyển vòng lặp sang query chỉ vì query ngắn hơn. Kiểm tra execution plan và semantics trên database thật.

### 7.2. Java Stream: khai báo phép biến đổi

Một chuỗi vòng lặp có thể chuyển thành map/filter/grouping nếu các lambda không che giấu I/O hoặc mutation. So sánh kết quả theo cả duplicate và order mà API cam kết.

### 7.3. Logic và constraint: khai báo quan hệ

Tách miền biến, constraint và objective khỏi thủ tục tìm kiếm. Kiểm tra solution set hoặc selected solution theo đúng hợp đồng. Không dựa vào thứ tự constraint nếu solver có thể dùng heuristic khác.

### 7.4. DSL: tạo ngôn ngữ có ranh giới

Chỉ đưa vào DSL các operator, field và function cần thiết. Bảo đảm parser, semantic validation và evaluator dùng chung một contract; không cho DSL gọi tùy ý code host.

### 7.5. Desired state: mô tả trạng thái cần đạt

Một controller có thể nhận desired state và reconcile với actual state. Hợp đồng phải nói rõ ownership, drift policy, thời gian hội tụ, quyền và hành vi khi dependency chưa sẵn sàng.

## 8. Giữ hệ thống cũ sau một adapter

Adapter cho phép consumer hiện tại gọi một interface ổn định, trong khi implementation phía sau có thể thay đổi.

~~~java
interface ApprovalDecider {
    ApprovalResult decide(ApprovalFacts facts);
}

final class LegacyApprovalAdapter implements ApprovalDecider {
    private final LegacyApprovalService legacy;

    @Override
    public ApprovalResult decide(ApprovalFacts facts) {
        Decision decision = legacy.decide(toLegacyOrder(facts));
        return mapLegacyResult(decision);
    }
}
~~~

Sau đó có thể thêm DeclarativeApprovalAdapter triển khai cùng interface. Consumer không cần biết quyết định đến từ code cũ hay evaluator mới.

### 8.1. Anti-corruption layer

Anti-corruption layer chuyển đổi model cũ và model mới để thuật ngữ, nullability hoặc lifecycle của hệ thống cũ không rò rỉ vào domain mới. Ví dụ status dạng số nguyên trong database cũ có thể được ánh xạ sang enum ở domain mới.

### 8.2. Adapter không nên che mất lỗi mapping

Nếu giá trị cũ không ánh xạ được, trả lỗi rõ hoặc đưa vào quarantine theo contract. Không map mọi giá trị lạ thành một enum mặc định vì điều đó biến data error thành quyết định hợp lệ giả.

### 8.3. Giữ adapter mỏng

Nếu adapter chứa thêm nhiều business rule, nhóm sẽ có hai nơi quyết định. Hãy để adapter làm nhiệm vụ chuyển đổi dữ liệu và giao tiếp; policy nên có một owner duy nhất.

## 9. Dùng strangler pattern để thay thế từng phần

Strangler pattern đặt một ranh giới định tuyến trước implementation cũ và mới. Traffic được chuyển dần theo capability, tenant, loại giao dịch hoặc nhóm dữ liệu.

~~~mermaid
flowchart TD
    C["Existing consumers"] --> F["Stable facade / router"]
    F -->|"legacy cohort"| L["Legacy implementation"]
    F -->|"migrated cohort"| N["Declarative implementation"]
    L --> O["Shared contract output"]
    N --> O
    O --> S["Existing downstream systems"]
~~~

### 9.1. Chuyển theo capability

Ví dụ chuyển trước chức năng tính eligibility, sau đó mới chuyển pricing, rồi mới chuyển orchestration. Mỗi capability có contract và rollout riêng.

### 9.2. Chuyển theo cohort

Có thể bắt đầu với internal tenant, dữ liệu không nhạy cảm hoặc một tỷ lệ nhỏ traffic. Cohort phải xác định ổn định để cùng một đối tượng không bị chuyển qua lại giữa hai policy trong một quy trình.

### 9.3. Định tuyến phải có audit

Ghi route decision, policy version, implementation version và cohort. Khi có mismatch, cần biết yêu cầu đã chạy qua đường nào.

### 9.4. Tránh hai nơi cùng sở hữu cùng quy tắc

Trong giai đoạn chuyển đổi, old và new có thể cùng tồn tại nhưng phải có một source of truth cho quyết định chính thức. Nếu cả hai được phép ghi trạng thái, rất dễ tạo race và kết quả không xác định.

## 10. Chạy shadow để so sánh trước khi chuyển quyền quyết định

Shadow mode chạy implementation mới trên cùng input với implementation cũ, nhưng chỉ một bên được phép tạo side effect chính thức.

~~~mermaid
flowchart LR
    I["Same immutable input"] --> L["Legacy evaluator"]
    I --> N["New declarative evaluator"]
    L --> C["Compare decisions"]
    N --> C
    L --> E["Authoritative result"]
    C --> M["Mismatch metrics and samples"]
~~~

### 10.1. Shadow phải dùng cùng snapshot

Hai evaluator cần cùng facts, policy context, clock và schema version. Nếu một evaluator đọc database lần thứ hai sau khi dữ liệu thay đổi, mismatch không còn chỉ ra khác biệt implementation.

### 10.2. Shadow không được nhân đôi side effect

Không để cả hai implementation gửi email, trừ tiền, ghi trạng thái hoặc phát event thật. New evaluator chỉ tính kết quả và gửi kết quả đối chiếu tới nơi quan sát an toàn.

### 10.3. So sánh theo contract

So sánh decision, reason code, output fields, lỗi và những hiệu ứng được cam kết. Nếu reason text không phải contract ổn định, có thể so sánh reason code thay vì chuỗi thông báo.

### 10.4. Phân loại mismatch

Mỗi mismatch nên được gắn nguyên nhân sơ bộ:

- đặc tả hoặc mapping khác nhau;
- dữ liệu/context không giống nhau;
- semantics SQL/Java/DSL khác nhau;
- lỗi engine hoặc adapter;
- giả định chưa được ghi thành contract.

Không bỏ qua mismatch chỉ vì tỷ lệ nhỏ. Một trường hợp hiếm có thể liên quan tới tiền, quyền truy cập hoặc dữ liệu pháp lý.

## 11. Dùng contract tests và differential tests

Contract test xác nhận implementation đáp ứng hợp đồng. Differential test chạy old và new trên cùng input rồi so sánh kết quả.

### 11.1. Contract tests cho input và output

Kiểm tra:

- field bắt buộc và nullability;
- kiểu, đơn vị và miền giá trị;
- reason code;
- error code;
- invariant;
- version của policy;
- serialization/deserialization.

### 11.2. Differential tests

~~~java
for (ApprovalFacts facts : fixtures) {
    ApprovalResult oldResult = legacyAdapter.decide(facts);
    ApprovalResult newResult = declarativeAdapter.decide(facts);

    assertEquals(oldResult.decision(), newResult.decision());
}
~~~

Chỉ so sánh các trường mà contract yêu cầu giữ nguyên. Nếu migration chủ đích sửa một bug, fixture đó cần expected result đã được owner duyệt thay vì ép new luôn giống old.

### 11.3. Property-based tests

Sinh input theo miền dữ liệu, bao gồm biên, NULL, giá trị trùng và dữ liệu ngoài miền. Kiểm tra invariant của policy và so sánh old/new trên những input mà hành vi cũ được xác định.

### 11.4. Metamorphic tests

Kiểm tra quan hệ như thêm một điều kiện luôn đúng không đổi kết quả, hoặc đổi thứ tự hai predicate thuần không đổi kết quả. Chỉ dùng luật phù hợp với semantics và context thực tế.

### 11.5. Giữ regression corpus

Mọi mismatch đã được xác nhận cần trở thành fixture nhỏ, tái lập được. Ghi source, schema, policy version, input, expected output và engine version.

## 12. Tương thích dữ liệu và schema trong quá trình chuyển đổi

Một policy mới có thể cần field hoặc kiểu dữ liệu chưa có trong schema cũ. Không nên thay đổi producer và consumer cùng lúc nếu chúng được deploy độc lập.

### 12.1. Expand-contract migration

Một trình tự thường dùng:

1. **Expand:** thêm field hoặc schema mới theo cách tương thích.
2. **Dual-read hoặc backfill:** đọc dữ liệu cũ và mới, kiểm tra parity.
3. **Switch:** chuyển consumer sang field mới.
4. **Observe:** theo dõi lỗi và độ đầy đủ.
5. **Contract:** loại bỏ field cũ sau khi xác nhận không còn consumer.

### 12.2. Backfill phải có thể lặp an toàn

Backfill cần checkpoint, batch size, idempotency và cách tiếp tục sau lỗi. Ghi rõ snapshot hoặc cutoff để không bỏ sót bản ghi được tạo trong lúc backfill.

### 12.3. Schema evolution

Thêm field optional có thể tương thích với consumer cũ nếu serializer và schema registry hỗ trợ. Đổi kiểu, đổi ý nghĩa đơn vị hoặc đổi enum thường cần version mới và migration có kiểm soát.

### 12.4. Không dùng default để che dữ liệu thiếu

Nếu field mới không có trong dữ liệu cũ, default chỉ hợp lệ khi nghiệp vụ xác nhận ý nghĩa đó. Default tùy tiện có thể làm policy mới đưa ra quyết định sai nhưng không báo lỗi.

## 13. Versioning cho specification và policy

Đặc tả là một artifact có vòng đời. Khi policy thay đổi, cần biết quyết định nào được tạo theo version nào.

### 13.1. Tách version schema và version policy

Schema version mô tả hình dạng dữ liệu. Policy version mô tả quy tắc nghiệp vụ. Hai version có thể thay đổi độc lập.

Ví dụ:

~~~json
{
  "policy_id": "order-approval",
  "policy_version": "2.1",
  "schema_version": "3",
  "effective_from": "2026-12-01T00:00:00Z"
}
~~~

### 13.2. Quyết định lịch sử cần giữ provenance

Lưu policy version, input snapshot/reference, thời điểm đánh giá và implementation version phù hợp với yêu cầu audit. Nếu chỉ lưu kết quả APPROVED, sau này khó giải thích vì sao quyết định đó được tạo ra.

### 13.3. Không sửa nội dung policy cũ tại chỗ

Nếu một policy version đã được dùng cho quyết định thực tế, thay đổi nội dung nhưng giữ nguyên version sẽ làm mất khả năng tái hiện. Tạo version mới và định nghĩa effective time.

### 13.4. Tương thích ngược và xuôi

Kiểm tra consumer cũ đọc schema mới, consumer mới đọc dữ liệu cũ, và policy mới xử lý field vắng mặt ra sao. Tương thích phải được test bằng ma trận version, không chỉ dựa trên việc serializer không ném exception.

## 14. Cutover: chuyển quyền quyết định

Sau khi shadow và contract tests đạt, chuyển dần implementation mới thành đường chính.

Một kế hoạch cutover cần định nghĩa:

- điều kiện bắt đầu;
- cohort hoặc tỷ lệ traffic;
- metric theo dõi;
- ngưỡng mismatch/error/latency;
- người có quyền dừng rollout;
- cách quay lại;
- cách xử lý request đang chạy;
- cách giữ consistency của dữ liệu.

### 14.1. Tăng traffic theo bước

Ví dụ rollout 1%, 5%, 25%, 50%, rồi 100%. Các tỷ lệ chỉ là minh họa; chọn bước dựa trên blast radius và lượng dữ liệu đủ để phát hiện lỗi.

### 14.2. Không chuyển tiếp khi chỉ có số liệu tổng

Theo dõi mismatch theo policy version, cohort, loại dữ liệu và reason code. Một tỷ lệ tổng thấp có thể che một nhóm khách hàng hoặc một loại giao dịch bị lỗi hoàn toàn.

### 14.3. Chờ đủ chu kỳ nghiệp vụ

Một quy tắc chạy hàng tháng hoặc phụ thuộc event hiếm cần thời gian quan sát dài hơn một endpoint chạy liên tục. Đặt thời gian rollout theo chu kỳ dữ liệu và nghiệp vụ.

## 15. Rollback và xử lý dữ liệu đã tạo

Rollback code không tự động hoàn tác side effect đã xảy ra.

### 15.1. Phân biệt rollback implementation và rollback data

- Rollback implementation: chuyển router về adapter cũ.
- Rollback data: khôi phục hoặc bù trừ dữ liệu đã ghi sai.
- Rollback policy: chọn lại policy version có hiệu lực.

Ba việc này cần kế hoạch riêng.

### 15.2. Không xóa output chỉ vì đổi implementation

Nếu quyết định mới đã phát event hoặc kích hoạt downstream workflow, cần biết consumer đã xử lý đến đâu. Có thể cần compensating action hoặc correction event thay vì xóa trực tiếp.

### 15.3. Idempotency và deduplication

Mỗi side effect quan trọng nên có idempotency key hoặc business key để retry/cutover không tạo giao dịch trùng. Deduplication phải có retention và scope được định nghĩa.

### 15.4. Outbox cho database và event

Nếu cần commit trạng thái và phát event nhất quán, transactional outbox có thể lưu event cùng transaction với dữ liệu nghiệp vụ. Publisher gửi event sau commit; consumer cần idempotent vì delivery có thể được lặp.

## 16. Dual write và các rủi ro thường gặp

Dual write là ghi cùng một thay đổi vào hai nơi hoặc hai model trong giai đoạn migration. Nó dễ tạo trạng thái lệch nếu một ghi thành công và ghi còn lại thất bại.

### 16.1. Không coi hai lệnh ghi liên tiếp là một transaction

~~~java
legacyRepository.save(oldModel);
newRepository.save(newModel);
~~~

Nếu lệnh thứ hai lỗi, hai model không đồng bộ. Nếu hai hệ thống không chia sẻ transaction, cần outbox, CDC, retry idempotent hoặc một source of truth rõ ràng.

### 16.2. Ưu tiên một chiều đồng bộ trong mỗi giai đoạn

Trong một giai đoạn, chọn một nơi là nguồn dữ liệu chính; nơi còn lại được cập nhật bằng replication hoặc projection. Tránh để hai bên cùng sửa cùng field.

### 16.3. Theo dõi reconciliation lag

Đo số record chờ đồng bộ, tuổi record lâu nhất, retry count và mismatch theo key. Có ngưỡng cảnh báo và cách sửa lệch có thể tái lập.

### 16.4. Xác định điểm dừng dual write

Dual write không nên trở thành trạng thái lâu dài. Đặt ngày kết thúc, điều kiện parity và người chịu trách nhiệm loại bỏ đường ghi cũ.

## 17. Tích hợp SQL, Stream, DSL và desired state với hệ thống hiện hữu

Một hệ thống có thể dùng nhiều dạng khai báo trong cùng kiến trúc. Cần thống nhất hợp đồng ở ranh giới giữa chúng.

~~~mermaid
flowchart TD
    A["Legacy application"] --> B["Stable domain contract"]
    B --> C["Specification registry"]
    C --> D["SQL query adapter"]
    C --> E["Java Stream evaluator"]
    C --> F["DSL / rule evaluator"]
    C --> G["Desired-state controller"]
    D --> H["Data store"]
    E --> I["In-memory / event pipeline"]
    F --> J["Decision result"]
    G --> K["Managed resources"]
~~~

### 17.1. Dùng contract trung lập với backend

Domain contract nên định nghĩa kiểu, đơn vị, nullability, error code và semantics. Adapter chịu trách nhiệm chuyển sang SQL, Java, DSL hoặc API của controller.

### 17.2. Không giả định các backend tự nhiên tương đương

SQL có UNKNOWN khi NULL; Java Boolean chỉ có true/false; một DSL có thể tự định nghĩa null semantics; desired-state engine có thể hội tụ bất đồng bộ. Cần quy định mapping rõ và test parity.

### 17.3. Tách read path và write path

Có thể chuyển read/query trước vì dễ chạy shadow và so sánh. Write path cần thêm transaction, idempotency, audit và rollback; chuyển sau khi read contract ổn định thường giảm rủi ro.

### 17.4. Adapter là ranh giới quan trọng

Adapter chuyển model và semantics tại biên. Nó cũng là nơi kiểm tra quyền, timeout, retry, parameter binding và error mapping. Đừng để các chi tiết backend lan vào domain contract.

## 18. Quan sát và đo lường migration

Migration cần dashboard riêng để nhóm biết implementation mới đang được dùng ra sao.

Các metric hữu ích:

- traffic theo legacy/new và policy version;
- decision mismatch count/rate;
- input validation failure;
- unknown field hoặc schema version;
- latency p50/p95/p99;
- timeout và dependency error;
- duplicate effect hoặc idempotency hit;
- outbox lag và reconciliation lag;
- rollback count;
- số consumer còn gọi đường cũ.

### 18.1. Log quyết định có provenance

Mỗi decision nên ghi decision id, policy id/version, implementation version, correlation id, reason code và timestamp. Không log toàn bộ dữ liệu nhạy cảm nếu chỉ cần key giả danh để điều tra.

### 18.2. Theo dõi mismatch có ý nghĩa

Một mismatch cần có sample đủ để tái hiện: policy version, input snapshot/reference, old result, new result và reason code. Giới hạn quyền truy cập và retention cho dữ liệu này.

### 18.3. Theo dõi consumer cũ

Trước khi xóa adapter cũ, đo request count và caller identity. Mã cũ có thể còn được gọi bởi batch job, script vận hành hoặc consumer ít chạy.

## 19. Bảo mật và quyền trong quá trình chuyển đổi

Đặc tả khai báo có thể làm quy tắc trở nên dễ sửa hơn, nhưng cũng làm thay đổi ai có quyền thay đổi hành vi.

### 19.1. Quyền sửa policy không đồng nghĩa quyền triển khai code

Nếu business user được sửa DSL, cần phân quyền theo policy, field, operator và environment. Không cho phép policy mới truy cập dữ liệu hoặc function ngoài whitelist.

### 19.2. Validate trước khi publish

Một policy mới cần parse, type check, semantic validation, contract tests và approval phù hợp trước khi có hiệu lực.

### 19.3. Audit thay đổi

Ghi ai thay đổi, thay đổi gì, lý do, version trước/sau, người duyệt và thời điểm hiệu lực. Với policy ảnh hưởng tài chính hoặc quyền truy cập, cần quy trình review chặt hơn.

### 19.4. Tách môi trường

Cho phép thử policy trên fixture hoặc dữ liệu đã ẩn danh trước khi triển khai production. Không dùng shadow mode làm lý do để sao chép dữ liệu nhạy cảm sang môi trường không được phép.

## 20. Quản trị ownership và vòng đời đặc tả

Mỗi specification cần có owner kỹ thuật và owner nghiệp vụ.

Owner nghiệp vụ chịu trách nhiệm xác nhận ý nghĩa và effective date. Owner kỹ thuật chịu trách nhiệm parser/evaluator, compatibility, performance, security và vận hành.

Một vòng đời có thể gồm:

1. Draft;
2. Review;
3. Validated;
4. Approved;
5. Scheduled;
6. Active;
7. Deprecated;
8. Retired.

### 20.1. Review nội dung, không chỉ review cú pháp

Một DSL parse thành công vẫn có thể mô tả quy tắc sai. Review cần ví dụ đầu vào/đầu ra, boundary, NULL, quyền và tác động downstream.

### 20.2. Không để policy production bị sửa âm thầm

Policy đã active nên bất biến theo version. Thay đổi tạo version mới và có audit trail.

### 20.3. Deprecation có thông báo và thời hạn

Thông báo consumer, version bị loại, mốc chuyển đổi và cách phát hiện caller còn tồn tại. Chỉ xóa khi có bằng chứng không còn traffic và các owner đã xác nhận.

## 21. Kế hoạch migration theo giai đoạn

Một kế hoạch tổng quát:

| Giai đoạn | Công việc | Điều kiện hoàn tất |
|---|---|---|
| 1. Discover | Tìm consumer, data flow, side effects và behavior hiện tại | Có sơ đồ ranh giới và owner |
| 2. Characterize | Ghi fixture, expected/actual, edge cases | Có characterization suite |
| 3. Contract | Định nghĩa input, output, errors, invariants và version | Contract được owner duyệt |
| 4. Extract | Tách pure decision khỏi effect và tạo adapter | Legacy path vẫn chạy, test độc lập |
| 5. Implement | Xây evaluator/specification mới | Contract tests pass |
| 6. Shadow | Chạy đối chiếu trên cùng input | Mismatch được giải thích và nằm trong ngưỡng đã duyệt |
| 7. Canary | Chuyển cohort nhỏ | Metric ổn định qua chu kỳ nghiệp vụ |
| 8. Cutover | Tăng traffic và chuyển ownership | New path là authoritative |
| 9. Retire | Ngừng consumer cũ, bỏ adapter và cleanup | Không còn dependency, rollback window kết thúc |

### 21.1. Định nghĩa exit criteria trước khi bắt đầu

Mỗi giai đoạn cần điều kiện đo được. Ví dụ shadow không thể hoàn tất chỉ vì đã chạy đủ bảy ngày; cần xác định số mẫu, cohort, mismatch class, error rate và loại giao dịch phải được bao phủ.

### 21.2. Không đồng nhất 100% parity với đúng nghiệp vụ

Nếu implementation cũ có bug đã xác nhận, new path có thể khác một cách có chủ đích. Mismatch đó cần expected result mới, owner approval và migration note. Parity chỉ là mục tiêu cho hành vi cần giữ.

### 21.3. Retire là một công việc có kế hoạch

Loại bỏ code cũ cần kiểm tra caller, dashboard, alert, documentation, runbook, permission và dữ liệu lưu trữ. Nếu chỉ ngừng route mà không xóa dependency, hệ thống vẫn mang chi phí vận hành của hai cách làm.

## 22. Ví dụ xuyên suốt: chuyển quy tắc phê duyệt đơn hàng

Giả sử hệ thống cũ dùng service Java để duyệt đơn hàng, ghi trạng thái và phát event.

### Bước 1: Ghi lại hành vi hiện tại

Tạo fixture cho status READY/PENDING, tổng tiền dưới/bằng/trên ngưỡng, currency khác nhau, field thiếu và duplicate request. Xác nhận expected với owner nghiệp vụ.

### Bước 2: Định nghĩa contract

Input là ApprovalFacts bất biến; output là ApprovalResult gồm decision, reason code và policy version. Lỗi dữ liệu được phân biệt với lỗi dependency.

### Bước 3: Tách decision khỏi effect

Legacy service tiếp tục ghi database và publish event, nhưng gọi qua ApprovalDecider. Đây là seam để thay evaluator.

### Bước 4: Xây policy mới

Policy khai báo minimumTotal, allowedStatuses và currency rules. Validator kiểm tra kiểu, miền và completeness trước khi policy được publish.

### Bước 5: Chạy differential/shadow

Với cùng ApprovalFacts, chạy legacy decision và declarative evaluator. Chỉ legacy result được commit; kết quả mới dùng để đo mismatch.

### Bước 6: Phân tích mismatch

Nếu new path từ chối đơn có total bằng ngưỡng, kiểm tra operator lớn hơn hay lớn hơn bằng. Nếu mismatch chỉ xuất hiện với currency khác, kiểm tra đơn vị và conversion. Nếu chỉ xuất hiện khi field NULL, kiểm tra nullability contract.

### Bước 7: Canary và cutover

Chuyển một cohort nhỏ sang new evaluator. Router ghi policy version và implementation path. Theo dõi mismatch, latency, error rate và downstream event.

### Bước 8: Retire legacy rule

Sau khi các cohort đã chuyển, caller cũ không còn traffic và rollback window kết thúc, loại bỏ rule cũ. Giữ policy history và audit record để tái hiện quyết định lịch sử.

## 23. Những sai lầm thường gặp khi migration

- **Viết lại trước khi hiểu behavior:** bỏ sót ngoại lệ lịch sử hoặc contract ngầm.
- **Dùng output cũ làm chuẩn tuyệt đối:** giữ nguyên bug đã biết.
- **Chuyển cả decision và side effect cùng lúc:** khó xác định nguồn mismatch và rollback.
- **Không có adapter:** consumer bị buộc thay đổi đồng loạt.
- **Dual write không có source of truth:** tạo dữ liệu lệch và race.
- **Shadow có side effect:** gửi event hoặc ghi dữ liệu hai lần.
- **So sánh trên hai snapshot khác nhau:** mismatch không phản ánh implementation.
- **Không version policy:** không thể giải thích quyết định lịch sử.
- **Thay schema phá consumer cũ:** rollout cần đồng bộ tất cả service.
- **Dùng default để che field thiếu:** biến data error thành quyết định hợp lệ giả.
- **Chuyển 100% traffic quá sớm:** tăng blast radius trước khi quan sát đủ.
- **Không có rollback data:** code quay lại nhưng dữ liệu sai vẫn tồn tại.
- **Để adapter thành nơi chứa business rule:** tạo thêm một implementation thứ hai.
- **Không retire đường cũ:** hệ thống phải duy trì hai cách thực thi mãi mãi.

## 24. Bài tập tự kiểm tra

### Bài 1: Chọn lát cắt migration

Một service có 12 nhánh nghiệp vụ và 4 side effect. Hãy chọn phần đầu tiên nên chuyển sang specification, nêu input/output contract và lý do chọn.

### Bài 2: Characterization test

Thiết kế fixture cho quy tắc phê duyệt có ngưỡng tiền, status và currency. Trường hợp nào ghi nhận behavior cũ, trường hợp nào cần owner xác nhận expected mới?

### Bài 3: Tách decision và effect

Refactor một method vừa kiểm tra điều kiện vừa ghi database và publish event. Xác định pure core, effect boundary và cách giữ transaction.

### Bài 4: Shadow execution

Một evaluator mới khác evaluator cũ ở 0,2% request. Hãy phân loại mismatch, xác định sample cần lưu và giải thích vì sao không thể tự động bỏ qua tỷ lệ nhỏ.

### Bài 5: Schema migration

Policy mới cần field riskScore nhưng dữ liệu cũ chưa có. Thiết kế expand, backfill, dual-read, switch và contract; xác định default nào được phép.

### Bài 6: Dual write

Hai repository không chia sẻ transaction. Một lần ghi legacy thành công nhưng ghi model mới thất bại. Hãy đề xuất source of truth, retry, outbox/CDC và reconciliation.

### Bài 7: Versioning

Một policy thay ngưỡng từ 100.000 lên 120.000. Làm sao xác định policy áp dụng cho quyết định trước và sau thời điểm hiệu lực?

### Bài 8: Rollback

New path đã phát event cho downstream trước khi phát hiện bug. Hãy nêu khác biệt giữa rollback code, correction event và data repair.

### Bài 9: Exit criteria

Đặt tiêu chí đo được cho shadow, canary, cutover và retire của một query engine mới.

## 25. Ghi nhớ

Chuyển từ mã hiện có sang đặc tả có hợp đồng là một quá trình tiến hóa có kiểm soát. Bắt đầu bằng việc hiểu và ghi lại behavior, xác định input/output/invariant, chọn một lát cắt nhỏ, tách quyết định thuần khỏi side effect và đặt adapter tại ranh giới. Sau đó chạy contract tests, differential tests và shadow execution trên cùng snapshot trước khi chuyển traffic.

Mỗi specification cần owner, version, effective time và provenance. Schema migration, dual write, rollback và cleanup phải có kế hoạch riêng; một lần rollback code không tự hoàn tác dữ liệu hoặc event đã phát. Chuyển từng cohort, quan sát mismatch và metric, chỉ retire implementation cũ khi không còn consumer và rollback window đã kết thúc. SQL, Java Stream, logic/constraint, DSL và desired state có thể cùng tồn tại nếu chúng chia sẻ contract rõ ràng và adapter bảo toàn semantics tại từng ranh giới.
