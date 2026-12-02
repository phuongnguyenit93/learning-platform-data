# Kiểm thử timeout với kết quả ghi chưa xác định

## 1. Bối cảnh và mục tiêu

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java cần đọc/ghi dữ liệu trên các mô hình NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Thiết kế driver, tính nhất quán, giao dịch, chỉ mục, mở rộng và xử lý lỗi sẽ không hoàn chỉnh nếu ứng dụng giả định rằng mọi lần gọi ghi trả về timeout đều chưa tạo thay đổi.

Giả sử dịch vụ đặt hàng gửi lệnh trừ một mặt hàng khỏi tồn kho. Máy chủ cơ sở dữ liệu đã lưu thay đổi nhưng phản hồi xác nhận bị mất trên đường truyền. Java client hết thời gian chờ và nhận ngoại lệ. Nếu ứng dụng coi timeout là thất bại rồi gửi một lệnh trừ mới, tồn kho có thể bị trừ **hai lần**. Ngược lại, nếu dừng mọi xử lý khi gặp timeout, người dùng có thể nhận thông báo thất bại dù đơn hàng đã được ghi.

Chủ đề này là **kiểm thử timeout với kết quả ghi chưa xác định** (*ambiguous/unknown write outcome*). Sau khi học, người học cần:

1. Phân biệt lỗi vận chuyển, xác nhận từ cơ sở dữ liệu, trạng thái giao dịch và kết quả nghiệp vụ.
2. Thiết kế lệnh ghi, khóa idempotency, receipt và quy trình đối soát đủ để thử lại mà không nhân đôi tác động nghiệp vụ.
3. Tạo được các kịch bản lỗi **trước khi ghi**, **sau khi ghi nhưng trước phản hồi**, **đang commit** và **khi đối soát**.
4. Kiểm thử có bằng chứng trên MongoDB, Redis, Cassandra và Neo4j thay vì chỉ giả lập ném ngoại lệ ở client.
5. Định nghĩa tiêu chí chấp nhận, quan sát vận hành và runbook xử lý khi không thể xác nhận kết quả trong thời hạn.

Phạm vi bài tập trung vào **ghi dữ liệu**, không chỉ timeout của truy vấn đọc. Một timeout đọc có thể gây vấn đề về độ trễ; một timeout ghi còn có thể khiến hệ thống không biết thao tác đã có tác dụng hay chưa.

## 2. Timeout là một quan sát ở client, không phải kết luận về dữ liệu

Xét dòng thời gian tối giản:

~~~text
Java client              Network                Database
    |                       |                       |
    | --- write(request) -->| ---------------------> |
    |                       |                 kiểm tra lệnh
    |                       |                 ghi/commit dữ liệu
    |                       | <---- ACK/result ------ |
    |       X mất ACK       X                       |
    |  client timeout      |                       |
    |                       |                       |
    |  ? đã ghi hay chưa    |                 dữ liệu có thể đã đổi
~~~

Từ góc nhìn client, có ba khả năng quan trọng:

| Thực tế ở nơi lưu trữ | Client quan sát | Điều có thể kết luận |
| --- | --- | --- |
| Yêu cầu chưa đến máy chủ hoặc bị từ chối trước khi có tác động | Timeout hoặc lỗi kết nối | Có thể chưa ghi, nhưng ngoại lệ đơn lẻ thường không đủ để chứng minh |
| Máy chủ đã áp dụng tác động; ACK hoặc kết quả commit bị mất | Timeout | Tác động **có thể đã xảy ra** |
| Máy chủ đang xử lý, các replica chưa đồng thuận hoặc trạng thái commit chưa rõ | Timeout, lỗi xác nhận ghi, lỗi commit | Chưa đủ bằng chứng để gắn nhãn thành công hay thất bại |

Một yêu cầu có thể trả về **success** ở client trong khi mức xác nhận được cấu hình chưa đảm bảo sống sót qua mọi tình huống failover. Ngược lại, một lần ghi đã bền vững có thể không trả được success cho client. Vì vậy cần phân biệt:

- **Accepted:** máy chủ hoặc API đã nhận yêu cầu; chưa đồng nghĩa đã ghi.
- **Applied:** tác động đã được thực hiện ở phạm vi node/transaction được xét.
- **Acknowledged:** client nhận được phản hồi ở mức write concern/consistency/durability đã cấu hình.
- **Durable:** tác động đáp ứng cam kết độ bền của hệ thống, không phải lúc nào cũng suy ra từ một ACK mặc định.
- **Visible:** thao tác đọc nhìn thấy kết quả dưới mô hình nhất quán, replica và phiên làm việc cụ thể.
- **Confirmed business outcome:** có bằng chứng đủ mạnh rằng lệnh nghiệp vụ đã hoàn thành đúng một lần, bị từ chối chắc chắn hoặc vẫn chưa xác định.

Mục tiêu của bài kiểm thử là xác nhận **hành vi của ứng dụng trong cả ba trạng thái: thành công, thất bại được chứng minh và chưa xác định**, đồng thời không làm mất thông tin trạng thái thứ ba.

## 3. Mô hình trạng thái nghiệp vụ để kiểm thử

Ví dụ một lệnh ghi:

~~~json
{
  "operationId": "op-2026-000137",
  "accountId": "account-A",
  "amount": 500,
  "currency": "VND"
}
~~~

Một số định danh cần phân biệt:

- **operationId/idempotencyKey:** nhận diện *một ý định nghiệp vụ*, ổn định trong mọi lần retry của cùng ý định. Phải có phạm vi rõ: loại lệnh, người/đơn vị sở hữu, thời gian lưu giữ.
- **attemptId:** nhận diện một lần gọi mạng; mỗi retry có attemptId mới. Không dùng attemptId làm khóa chống xử lý lặp.
- **requestHash:** fingerprint dạng chuẩn hóa của nội dung nghiệp vụ cần giữ nguyên; phát hiện dùng cùng key với nội dung khác. Phải bao gồm những trường quyết định tác động, không dựa vào serialization có thứ tự bất định.
- **receipt/result:** bản ghi gắn operationId với requestHash và kết quả đã cam kết, hoặc trạng thái quy trình được định nghĩa rõ.

Nên mô hình hóa kết quả công khai của ứng dụng:

| Kết quả | Bằng chứng tối thiểu | Hành vi client |
| --- | --- | --- |
| CONFIRMED_SUCCESS | Có receipt hoặc trạng thái nghiệp vụ bền vững phù hợp với operationId và requestHash | Trả cùng kết quả cho mọi retry |
| CONFIRMED_REJECTED | Có từ chối chắc chắn, không phát sinh tác động, ví dụ validation trước ghi hoặc receipt từ chối trong giao dịch | Không thử lại lệnh không hợp lệ |
| UNKNOWN | Timeout/lỗi mạng/lỗi commit mà chưa có bằng chứng xác nhận kết quả | Giữ operationId, đối soát hoặc retry an toàn |
| CONFLICT | operationId đã tồn tại nhưng requestHash khác, hoặc quy tắc nghiệp vụ không cho phép áp dụng | Báo xung đột, không ghi tiếp |

**Không đồng nhất UNKNOWN với FAILED.** Nếu giao diện cần phản hồi khi kết quả chưa rõ, có thể trả mã 202 Accepted kèm operationId/status endpoint, hoặc một mã lỗi có hợp đồng retry rõ ràng. Mã HTTP cụ thể phụ thuộc thiết kế API; bất biến cần giữ là không hứa "chưa ghi" khi chưa có bằng chứng.

## 4. Vì sao thử lại nguyên lệnh đôi khi an toàn, đôi khi không?

Lệnh **idempotent** là lệnh mà việc áp dụng lặp lại theo cùng ngữ nghĩa không thay đổi kết quả sau lần đầu, trong những điều kiện được định nghĩa.

| Lệnh | Đặc điểm | Rủi ro khi timeout và retry |
| --- | --- | --- |
| Gán thuộc tính thành giá trị cố định: status="PAID" | Có thể idempotent về giá trị cuối | Vẫn có thể tạo event/audit/side effect lặp nếu không kiểm soát |
| Upsert document cùng khóa và cùng nội dung | Thường idempotent về trạng thái document | Có thể thay timestamp, version, event hoặc ghi lên dữ liệu mới hơn |
| Tăng bộ đếm +1; trừ tồn kho -1 | Không idempotent nếu không có điều kiện/receipt | Một lần retry có thể tăng hoặc giảm thêm |
| Tạo đơn với ID ngẫu nhiên tại server | Không có định danh cố định | Retry có thể sinh đơn thứ hai |
| Tạo đơn với orderId cố định và ràng buộc duy nhất | Có cơ sở chống tạo trùng | Phải phân biệt payload giống/khác và trạng thái giao dịch |
| Chuyển tiền, thanh toán qua hệ ngoài | Có nhiều tác động liên quan | Cần cơ chế idempotency và đối soát xuyên hệ thống |

Đánh giá **idempotency nghiệp vụ**, không chỉ tính idempotent của cú pháp. Một lệnh SET cố định có thể kích hoạt webhook hai lần; một lệnh INSERT IF NOT EXISTS chỉ chống tạo trùng bản ghi receipt nhưng không bảo vệ cập nhật ở bảng khác nếu hai bước không được phối hợp an toàn.

## 5. Mô hình bảo vệ: khóa cố định + kết quả bền vững + nguyên tử

Mẫu thiết kế thuận lợi cho kiểm thử gồm:

~~~text
             submit(operationId, requestHash, command)
                          |
                          v
              Tìm receipt của operationId
                 /                    \
         đã tồn tại                   chưa tồn tại
              |                              |
    hash khác? -> CONFLICT       áp dụng effect + ghi receipt
              |                      trong một ranh giới
    hash giống -> trả lại                    nguyên tử
         kết quả cũ                           |
                                              v
                                      trả cùng kết quả
                                (hoặc client mất ACK -> UNKNOWN)
~~~

Một receipt hữu ích thường chứa:

~~~json
{
  "operationId": "op-2026-000137",
  "requestHash": "sha256-of-canonical-business-command",
  "state": "COMMITTED",
  "resultRef": "order-5491",
  "committedAt": "2026-11-29T10:30:00Z"
}
~~~

Các điều kiện bắt buộc:

1. **Cùng key, cùng payload:** replay trả lại kết quả đã cam kết mà không thực hiện effect lần nữa.
2. **Cùng key, khác payload:** trả CONFLICT; không dùng payload mới để sửa kết quả cũ.
3. **Hai yêu cầu song song cùng key:** tối đa một lần có hiệu lực; cả hai không được cùng vượt kiểm tra "chưa tồn tại".
4. **Receipt và effect phải có quan hệ nguyên tử hoặc một quy trình có thể phục hồi.** Ghi receipt rồi mất kết nối trước khi thực hiện effect có thể làm retry tưởng đã hoàn tất; thực hiện effect trước rồi mới lưu receipt có thể làm retry nhân đôi effect.
5. **Thời hạn lưu receipt phải bao phủ thời hạn retry và độ trễ có thể xảy ra.** Hết TTL trong khi client còn retry có thể biến một lệnh cũ thành lệnh mới.
6. **Khóa phải được phân vùng phạm vi hợp lý.** Chẳng hạn (tenant, operation type, operationId) thay vì một chuỗi do khách bất kỳ có thể chiếm dụng.

Trong một giao dịch CSDL, có thể ghi receipt và effect cùng transaction. Nếu hiệu ứng còn nằm ở hệ bên ngoài, cần dùng outbox/inbox, idempotency của bên nhận và đối soát; không thể đơn giản tuyên bố có "exactly once" xuyên qua mạng.

## 6. Chọn điểm quan sát để có bằng chứng, không chỉ đoán

Khi một lời gọi nhận timeout, có thể kiểm tra theo thứ tự:

1. **Tra receipt** bằng operationId, requestHash và phạm vi định danh.
2. **Tra trạng thái nghiệp vụ** theo định danh ổn định (orderId, paymentId, eventId) nếu receipt không tách riêng.
3. **Tra bằng điều kiện nhất quán phù hợp**: replica, read concern, consistency level, session/bookmark, cách đọc sau commit và failover đều ảnh hưởng độ tin cậy.
4. **Đợi và kiểm tra lại trong ngân sách thời gian hữu hạn** nếu hệ phân tán có độ trễ visibility.
5. **Nếu vẫn không rõ**, giữ UNKNOWN để đối soát thủ công/tự động, hoặc retry cùng khóa chỉ khi giao thức đã bảo vệ việc xử lý lặp.

Một lệnh đọc trả về "không tìm thấy" không luôn chứng minh rằng bản ghi chưa từng được commit: có thể đọc từ replica chậm, projection bất đồng bộ, sai partition, snapshot cũ hoặc do transaction chưa hoàn tất. Một receipt trả về COMMITTED từ nguồn lưu trữ tin cậy có giá trị chứng cứ mạnh hơn một màn hình dashboard vừa làm mới.

Nên xác định **oracle kiểm thử** (nguồn kết luận sự thật) trước khi bơm lỗi:

| Cần chứng minh | Oracle nên dùng | Không đủ nếu dùng riêng |
| --- | --- | --- |
| Không tạo hai order cho cùng operationId | Kiểm tra duy nhất theo operationId trong hệ chính, số effect đã commit | Chỉ đếm số HTTP 200 |
| Không trừ tồn kho hai lần | So sánh tồn kho/version và receipt/effect theo transaction | Chỉ đọc một replica chưa đồng bộ |
| Không phát webhook lặp | Outbox/inbox receipt tại từng bên nhận và log gửi | Chỉ nhìn log service gửi |
| Cùng key khác payload bị từ chối | Receipt hash + mã xung đột; trạng thái không đổi | Chỉ kiểm tra exception type |
| Mọi UNKNOWN cuối cùng có kết luận hoặc escalation | Trạng thái operation sau đối soát có thời hạn và dashboard | Chỉ dựa vào auto retry "đã chạy xong" |

## 7. Các ranh giới lỗi phải kiểm thử

Để tái hiện unknown outcome, cần điều khiển lỗi ở đúng điểm xảy ra. Một bộ test chỉ ném TimeoutException trước khi chạm database **không kiểm chứng** trường hợp server đã commit nhưng client không nhận ACK.

| Điểm bơm lỗi | Tình huống | Điều kỳ vọng |
| --- | --- | --- |
| F0: trước khi gửi | Client không gửi được yêu cầu hoặc timeout khi lấy kết nối | Effect bằng 0; không được suy diễn chung cho mọi timeout |
| F1: đang gửi | Request bị cắt, máy chủ có thể nhận toàn bộ hoặc một phần tùy giao thức | Ứng dụng chuyển UNKNOWN nếu không có bằng chứng; đối soát |
| F2: sau khi máy chủ áp dụng nhưng trước ACK | Server đã commit; proxy cắt chiều phản hồi | Client UNKNOWN; receipt/effect tồn tại; retry cùng key không gây effect thứ hai |
| F3: đang commit/chờ write concern | Commit hoặc replication có thể hoàn tất sau khi client timeout | Phải xác minh bằng oracle với mức nhất quán phù hợp |
| F4: sau ACK ở driver, trước khi service lưu/công bố kết quả | App chết hoặc HTTP response mất | Người gọi retry cùng key và nhận lại kết quả cũ |
| F5: trong lúc đối soát | Read timeout, replica chưa thấy, dịch vụ restart | UNKNOWN còn được lưu; retry đối soát không làm nhân đôi effect |
| F6: failover và chuyển node | Primary/leader đổi khi request đang chạy | Đối soát trên topology mới; không giả định ACK, durability và visibility như nhau |
| F7: receipt hết hạn hoặc bị xóa | Client retry muộn sau TTL/retention | Phải có chính sách từ chối hoặc phục hồi; không âm thầm tạo effect lần nữa |

Trong F2, cần **bằng chứng commit từ phía backend** (ví dụ marker/receipt hoặc failpoint ở mức server), rồi mới cắt ACK. Cắt mạng ngẫu nhiên bằng proxy sau một khoảng chờ thường **không đảm bảo** đã rơi vào F2; lúc đó test chỉ chứng minh "có timeout", chưa chứng minh unknown-after-commit.

## 8. Ma trận kiểm thử chung

Xây dựng test từ các trục độc lập:

| Trục | Giá trị gợi ý |
| --- | --- |
| Điểm lỗi | F0–F7 ở mục 7 |
| Loại lệnh | create, replace/upsert, increment/decrement, multi-step transaction |
| Kết quả mạng | ACK bình thường, timeout, connection reset, response drop |
| Lần gọi lại | Không retry, retry tuần tự, retry song song |
| Payload | Cùng hash, hash khác, payload lỗi validation |
| Topology | Một node, replica, failover, reconnect |
| Mức nhất quán | Mức mặc định, mức đảm bảo theo yêu cầu ứng dụng |
| Điều kiện tài nguyên | Tải bình thường, pool cạn, backlog, retry storm |
| Đối soát | Có receipt, không tìm thấy, đọc lỗi, dữ liệu tạm chưa visible |

Không cần lấy tích Descartes của tất cả trường hợp. Chọn bộ tối thiểu có tính phân biệt:

1. Timeout trước gửi, effect không xảy ra.
2. Timeout sau commit và mất ACK, effect xảy ra đúng một lần.
3. Timeout không rõ điểm rơi; hệ thống giữ UNKNOWN và đối soát.
4. Retry cùng key sau timeout, không phát sinh bản ghi/effect thứ hai.
5. Hai retry đồng thời cùng key, cùng hash; kết quả hội tụ về một effect.
6. Hai retry cùng key nhưng khác hash; một lệnh bị từ chối.
7. Ghi thành công nhưng HTTP response tới người dùng bị mất.
8. Retry khi primary/leader đổi và khi client tái kết nối.
9. Backend không thể đọc receipt trong thời hạn; operation vẫn UNKNOWN và có escalation.
10. Receipt/TTL sắp hết hạn; chính sách retry muộn được kiểm chứng.

Điều quan trọng là test kiểm tra **trạng thái sau cùng**, **số lần effect nghiệp vụ**, **receipt**, **cách client biểu diễn UNKNOWN** và **khả năng phục hồi**, chứ không chỉ kiểm tra ngoại lệ timeout.

## 9. Thiết kế cổng Java để cô lập ý định ghi và kết quả

Thay vì để controller gọi thẳng database rồi coi mọi IOException là thất bại, đặt một giao diện trả lại thông tin kết quả có ý nghĩa:

~~~java
public record WriteCommand(
        String operationId,
        String requestHash,
        String aggregateId,
        long delta) {}

public enum WriteStatus {
    CONFIRMED_SUCCESS,
    CONFIRMED_REJECTED,
    UNKNOWN,
    CONFLICT
}

public record WriteResolution(
        WriteStatus status,
        String operationId,
        String resultReference,
        String diagnosticCode) {}

public interface WriteGateway {
    WriteResolution submit(WriteCommand command);
    WriteResolution reconcile(String operationId, String requestHash);
}
~~~

Nên để application service chịu trách nhiệm giữ nguyên operationId qua retries. Adapter MongoDB, Redis, Cassandra hoặc Neo4j cung cấp cách ghi, tìm receipt và phân loại lỗi tương ứng. Việc chuyển exception thành UNKNOWN phải xét từng driver và từng giai đoạn; không nên viết catch(Exception) rồi mặc định coi mọi lỗi là "đã ghi".

Trong ứng dụng thực, lệnh cần thêm thông tin scope và xác thực quyền sở hữu operationId; requestHash phải tính từ payload chuẩn hóa. Ví dụ trên chỉ làm rõ hợp đồng kiểm thử, không mô tả đầy đủ bảo mật hay giao dịch.

## 10. Mô hình kiểm thử đơn vị: commit thành công nhưng ACK bị mất

Đoạn code sau cố ý tạo một **fake store đồng bộ** có ranh giới nguyên tử trong bộ nhớ. Nó ghi effect và receipt trước rồi ném timeout để mô phỏng F2. Đây là kiểm thử logic retry của ứng dụng, **không thay thế** integration test về durability, failover hay hành vi driver.

~~~java
import java.util.HashMap;
import java.util.Map;

final class SimulatedTimeout extends RuntimeException {
    SimulatedTimeout() {
        super("ACK lost after commit");
    }
}

final class FakeAtomicWriteStore {
    record Receipt(String payloadHash, long resultingBalance) {}
    record Result(boolean wasNew, long balance) {}

    private final Map<String, Receipt> receipts = new HashMap<>();
    private final Map<String, Long> balances = new HashMap<>();
    private boolean loseNextAckAfterCommit;

    synchronized void loseNextAckAfterCommit() {
        loseNextAckAfterCommit = true;
    }

    synchronized Result apply(
            String operationId, String payloadHash,
            String accountId, long delta) {
        Receipt previous = receipts.get(operationId);
        if (previous != null) {
            if (!previous.payloadHash().equals(payloadHash)) {
                throw new IllegalArgumentException("IDEMPOTENCY_CONFLICT");
            }
            return new Result(false, previous.resultingBalance());
        }

        // Trong fake này, effect và receipt cùng ranh giới synchronized.
        long newBalance = balances.getOrDefault(accountId, 0L) + delta;
        balances.put(accountId, newBalance);
        receipts.put(operationId, new Receipt(payloadHash, newBalance));

        if (loseNextAckAfterCommit) {
            loseNextAckAfterCommit = false;
            throw new SimulatedTimeout();
        }
        return new Result(true, newBalance);
    }

    synchronized long balance(String accountId) {
        return balances.getOrDefault(accountId, 0L);
    }

    synchronized Receipt receipt(String operationId) {
        return receipts.get(operationId);
    }
}
~~~

JUnit 5 kiểm chứng **timeout không làm mất effect và retry không nhân đôi effect**:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AmbiguousWriteTest {
    @Test
    void commitSucceededButAckLostRetryMustNotApplyTwice() {
        FakeAtomicWriteStore store = new FakeAtomicWriteStore();
        store.loseNextAckAfterCommit();

        assertThrows(SimulatedTimeout.class,
                () -> store.apply("op-7", "hash-A", "account-1", 500));

        // Oracle đọc từ trạng thái đã ghi: thao tác thực sự xảy ra.
        assertEquals(500, store.balance("account-1"));
        assertNotNull(store.receipt("op-7"));

        // Retry CHÍNH XÁC cùng một ý định.
        FakeAtomicWriteStore.Result replay =
                store.apply("op-7", "hash-A", "account-1", 500);

        assertFalse(replay.wasNew());
        assertEquals(500, replay.balance());
        assertEquals(500, store.balance("account-1"));
    }

    @Test
    void sameKeyDifferentPayloadMustNotChangeBalance() {
        FakeAtomicWriteStore store = new FakeAtomicWriteStore();
        store.apply("op-8", "hash-A", "account-1", 500);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> store.apply("op-8", "hash-B", "account-1", 999));

        assertEquals("IDEMPOTENCY_CONFLICT", error.getMessage());
        assertEquals(500, store.balance("account-1"));
    }
}
~~~

Kiểm thử này còn chỉ ra một lỗi dễ mắc: nếu thay Map receipt bằng Map chỉ chứa boolean processed, ứng dụng không biết payload retry có giống payload gốc hay không; nếu giữ mỗi receipt nhưng không gắn được với effect nguyên tử, một sự cố giữa hai thao tác vẫn có thể tạo dữ liệu sai.

### 10.1. Kiểm thử đồng thời

Chạy nhiều task qua ExecutorService, cho tất cả gọi cùng operationId và requestHash, dùng CountDownLatch để bắt đầu gần như đồng thời. Kỳ vọng:

- Balance chỉ tăng một lần.
- Tất cả lời gọi hoàn tất (sau retry/đối soát nếu cần) cùng thấy một kết quả nghiệp vụ.
- Khi dùng cùng key với hash khác, chỉ một hash được chấp nhận; hash còn lại nhận CONFLICT.

Với fake dùng synchronized, có thể chứng minh bất biến trong một tiến trình. Với hệ thật, phải lặp lại bài kiểm thử trên **nhiều service instance** để xác nhận ràng buộc duy nhất/giao dịch ở backend chịu trách nhiệm đồng bộ, thay vì khóa trong JVM.

## 11. Chiến lược retry và đối soát có giới hạn

Một thuật toán xử lý unknown nên có ba nhánh độc lập: **retry an toàn**, **xác minh trạng thái**, **escalation khi hết ngân sách**.

~~~text
submit(opId, hash, command)
  |
  +--> confirmed success/rejected/conflict --> trả kết quả bền vững
  |
  +--> timeout/unknown
          |
          +--> reconcile(opId, hash) qua nguồn đọc tin cậy
          |       |
          |       +--> receipt đúng hash, committed --> success
          |       +--> receipt khác hash --> conflict
          |       +--> từ chối được chứng minh --> rejected
          |       +--> chưa thấy/đọc lỗi --> vẫn UNKNOWN
          |
          +--> nếu còn ngân sách và primitive an toàn với replay:
          |       retry CHÍNH operationId, payload, hash cũ
          |
          +--> hết deadline/không chắc chắn:
                  lưu trạng thái UNKNOWN + lịch reconcile + cảnh báo
~~~

Nguyên tắc retry:

- Dùng **cùng operationId**; một attempt mới không được tự sinh operationId mới.
- Retry có **exponential backoff + jitter**, giới hạn số lần và tổng deadline; tránh tạo retry storm.
- Phân biệt lỗi có thể retry (mất mạng, election, timeout) với lỗi chắc chắn không retry (validation, hash conflict, điều kiện nghiệp vụ không hợp lệ).
- Dù kết quả ban đầu UNKNOWN, retry không nên làm hỏng dữ liệu nhờ idempotency key và điều kiện nguyên tử.
- Bằng chứng không tìm thấy receipt ở một lần đọc chỉ được dùng để retry trong mô hình đã bảo vệ replay; không biến nó thành khẳng định "chưa commit".
- Khi kết quả vẫn UNKNOWN hết hạn, giữ operation ở hàng đợi reconcile; cho phép tra cứu trạng thái theo operationId.

Ví dụ chính sách cho môi trường thử: tối đa 3 attempt, tổng timeout ứng dụng 5 giây, đối soát lại ở mốc 1, 5, 30 giây. Các con số chỉ là **ví dụ để viết bài test**, không phải cấu hình tối ưu chung; phải dựa vào SLO, độ trễ p99, chi phí tải và độ bền của từng hệ.

## 12. MongoDB: retryable writes, write concern và commit không rõ kết quả

MongoDB có nhiều cơ chế liên quan nhưng không thay thế được idempotency nghiệp vụ:

1. **Retryable writes** của driver có thể retry một số lệnh được hỗ trợ trong những điều kiện nhất định. Nó không phải cam kết chống lặp mọi tác động nghiệp vụ trong mọi thời hạn, phiên, topology và đường xử lý.
2. **Write concern** quyết định mức xác nhận ghi. Timeout khi chờ write concern không đủ chứng minh thao tác chưa được áp dụng.
3. **Transaction:** khi commit trả về trạng thái không rõ, có thể gặp error label tương ứng với *unknown transaction commit result*. Cần xử lý theo giao thức retry commit và đối soát, thay vì tự ý chạy lại toàn bộ thân giao dịch với side effect ngoài database.
4. **Read concern/đường đọc:** một lần đọc từ replica chưa bắt kịp hoặc từ snapshot cũ không phải oracle đủ mạnh để bác bỏ commit.

### 12.1. Cấu trúc receipt và effect trong cùng transaction

Giả sử ghi thay đổi số dư và receipt cùng một MongoDB transaction, sau khi tạo **unique index** trên receipt.operationId (hoặc khóa ghép tenant/operation). Ví dụ định hướng bằng MongoDB Java Sync Driver:

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.inc;

void applyInTransaction(
        MongoClient client,
        MongoCollection<Document> receipts,
        MongoCollection<Document> balances,
        String operationId,
        String payloadHash,
        String accountId,
        long amount) {

    try (ClientSession session = client.startSession()) {
        session.startTransaction();
        try {
            receipts.insertOne(session, new Document("_id", operationId)
                    .append("hash", payloadHash)
                    .append("accountId", accountId)
                    .append("state", "COMMITTED"));

            var result = balances.updateOne(
                    session, eq("_id", accountId), inc("balance", amount));
            if (result.getMatchedCount() != 1) {
                throw new IllegalStateException("Account does not exist");
            }

            session.commitTransaction();
        } catch (RuntimeException exception) {
            // Trong hệ thật phải phân loại lỗi commit: kết quả có thể UNKNOWN.
            // Không gọi abort rồi khẳng định transaction chưa commit.
            throw exception;
        }
    }
}
~~~

Đây là **mảnh code minh họa ranh giới nguyên tử**, không phải transaction retry loop hoàn chỉnh. Phải tạo unique index hoặc dùng _id duy nhất, chọn read/write concern và thiết lập giao thức nhận diện duplicate key. Khi insert receipt đụng khóa, không tự động coi là thành công: đọc receipt có cùng key, so requestHash, lấy kết quả cũ hoặc trả CONFLICT. Khi commit timeout, trạng thái có thể là UNKNOWN; việc session bị đóng cũng không chứng minh rollback.

### 12.2. Những test MongoDB cần có

| Tình huống | Thao tác test | Oracle |
| --- | --- | --- |
| Lỗi trước khi gửi lệnh | Chặn request ở proxy | Không có receipt; effect bằng 0 |
| Transaction commit thành công, ACK mất | Đồng bộ với marker commit rồi cắt response | Có đúng 1 receipt và 1 effect; client báo UNKNOWN |
| Duplicate request | Gửi lại operationId/hash cũ | Không tăng balance lần nữa |
| Hash conflict | Gửi operationId cũ với hash mới | Không có effect mới; trả CONFLICT |
| Failover lúc commit | Thử trên replica set trong môi trường thử | Đối soát đúng, không kết luận rollback từ một timeout |
| Write concern timeout | Cấu hình tình huống replica ACK trễ | Không nhầm lỗi ACK với khẳng định "không ghi" |

MongoDB transaction xử lý error label có quy tắc khác nhau: các lỗi tạm thời của thân giao dịch có thể cần chạy lại transaction tùy trường hợp; **unknown commit result** cần xem xét retry commit trên transaction đang mở hoặc đối soát theo operationId khi không thể tiếp tục, tránh chạy lại các side effect ngoài transaction. Kiểm thử phải phân biệt rõ hai nhóm này.

## 13. Redis: lệnh có thể đã chạy dù socket bị timeout

Redis thường thực thi từng command một cách nguyên tử tại một node, nhưng client không thể kết luận lệnh chưa chạy chỉ vì socket read timeout. Ví dụ INCRBY có thể hoàn tất nhưng phản hồi nguyên mới bị mất. Retry INCRBY mà không bảo vệ sẽ tăng thêm.

Đối với hiệu ứng thuộc cùng một Redis node/slot, có thể dùng **Lua script** để kiểm tra receipt và cập nhật counter. Cần đặc biệt chú ý: Redis chạy script nguyên tử về mặt xen kẽ với client khác, nhưng **không rollback các lệnh đã thực hiện trước khi script gặp lỗi**. Ví dụ an toàn hơn dưới đây lưu balance và receipt trong **cùng một Redis hash key**, rồi thay đổi cả hai field bằng **một lệnh HSET** sau khi đã kiểm tra đầu vào. Nó phù hợp để minh họa dedupe của một aggregate, chưa phải mô hình ledger lâu dài:

~~~lua
-- KEYS[1]: account hash key, e.g. account:{account-1}
-- ARGV[1]: operationId scoped to account
-- ARGV[2]: requestHash covering accountId and delta
-- ARGV[3]: delta, bounded integer
local receiptField = "receipt:" .. ARGV[1]
local prior = redis.call("HGET", KEYS[1], receiptField)
if prior then
  if prior == ARGV[2] then
    return 0                    -- REPLAY: no second effect
  else
    return 2                    -- CONFLICT
  end
end

local previous = redis.call("HGET", KEYS[1], "balance")
local balance = tonumber(previous or "0")
local delta = tonumber(ARGV[3])
if not balance or not delta
   or delta ~= math.floor(delta)
   or math.abs(balance) > 9007199254740991 then
  return redis.error_reply("Invalid number")
end
local nextBalance = balance + delta
if math.abs(nextBalance) > 9007199254740991 then
  return redis.error_reply("Balance outside safe numeric range")
end

-- Một lệnh HSET cập nhật cả hai field trong cùng key.
redis.call("HSET", KEYS[1],
    "balance", tostring(nextBalance),
    receiptField, ARGV[2])
return 1                        -- FIRST APPLY
~~~

Ví dụ này minh họa idempotency cho một aggregate/counter, chưa lưu đầy đủ resultRef, dữ liệu audit, kiểm tra số dư âm hoặc tất cả quy tắc số học của một hệ thanh toán. Nó dùng số nguyên trong miền có thể biểu diễn chính xác bởi Lua number; ứng dụng tài chính thực tế phải chọn cách biểu diễn và primitive lưu tiền phù hợp hơn. Receipt ở các field của cùng hash **sẽ tăng theo số operationId**; phải thiết kế retention/archiving an toàn, chống eviction và tránh việc dọn receipt trước khi hết cửa sổ replay. Khi dùng script **nhiều key** trong Redis Cluster, các key phải cùng hash slot. Không gộp lệnh INCRBY rồi SET receipt trong hai lời gọi redis.call và tưởng rằng Redis sẽ rollback INCRBY nếu SET bị lỗi.

Các điểm kiểm thử Redis:

- Timeout sau khi EVAL đã cập nhật balance và receipt bằng HSET: lần thử lại cùng key trả replay, balance không tăng lần hai.
- Đụng cùng operationId với hash khác: trả conflict, counter giữ nguyên.
- Hai client song song chạy cùng script: chỉ một client tạo effect.
- Receipt bị dọn, mất do eviction hoặc hết hạn theo cơ chế ledger riêng trong lúc client còn retry: kiểm thử xem lệnh cũ có bị áp dụng lần hai không; chọn retention thích hợp hoặc chuyển receipt sang storage bền vững hơn.
- Redis restart/failover sau ACK hoặc ngay lúc ACK mất: kiểm tra cam kết durability theo AOF/RDB/replication đã cấu hình. Atomic trong một node **không đồng nghĩa** đã bền vững trước mọi failover.
- Khi cần đảm bảo mạnh hơn, hiểu chính xác công dụng/giới hạn các cơ chế WAIT, WAITAOF và cách triển khai; không diễn giải chúng thành giao dịch đồng thuận xuyên cluster.

Redis MULTI/EXEC cho phép nhóm lệnh theo cơ chế giao dịch riêng của Redis nhưng không tự giải quyết việc **không biết EXEC đã chạy hay chưa** khi phản hồi mất. Test phải có receipt hoặc trạng thái có thể đối soát.

## 14. Cassandra: write timeout, consistency và điều kiện ghi

Cassandra tổ chức dữ liệu theo partition, replica và consistency level. Khi client gặp write timeout, một số replica có thể đã nhận ghi hoặc ghi vẫn có thể lan truyền sau đó. Số replica ACK, cách coordinator xử lý và loại write ảnh hưởng kết quả, nhưng timeout nhìn từ client **không phải bằng chứng dữ liệu chưa tồn tại**.

### 14.1. Các lệnh có hành vi khác nhau

| Mẫu ghi Cassandra | Lưu ý khi retry |
| --- | --- |
| Upsert cùng primary key, cùng giá trị | Có thể cho trạng thái cuối giống nhau, nhưng timestamp/TTL, ghi cạnh tranh và cơ chế LWW vẫn cần xét |
| Counter increment | Không nên thử lại tùy ý sau timeout; increment có thể đã áp dụng |
| INSERT ... IF NOT EXISTS (LWT) | Có thể dùng để quyết định duy nhất một bản ghi nghiệp vụ; cần đọc kết quả điều kiện và xử lý timeout |
| Conditional update theo version | Giảm nguy cơ áp dụng lệnh cũ; cần quản lý phiên bản/điều kiện nhất quán |
| Receipt partition khác effect | Không có nguyên tử xuyên nhiều bước chỉ nhờ mỗi receipt IF NOT EXISTS; cần quy trình phục hồi |

Ví dụ nhận diện một command bằng khóa nghiệp vụ ổn định:

~~~sql
CREATE TABLE payment_commands (
    command_id text PRIMARY KEY,
    account_id text,
    amount bigint,
    payload_hash text,
    state text
);

INSERT INTO payment_commands (
    command_id, account_id, amount, payload_hash, state
) VALUES (?, ?, ?, ?, 'ACCEPTED')
IF NOT EXISTS;
~~~

Nếu bản ghi payment_commands **chính là hiệu ứng cần tạo**, INSERT IF NOT EXISTS có thể chống tạo hai command cùng khóa. Nếu hệ thống còn phải cập nhật số dư ở bảng khác, một bản ghi ACCEPTED **chưa chứng minh số dư đã đổi**. Cần thiết kế state machine, mô hình dữ liệu cùng partition/giao dịch phù hợp với khả năng Cassandra, hoặc xử lý idempotent từng bước qua outbox và reconciliation.

Đừng tự động diễn giải một LWT timeout là điều kiện đã trả FALSE, cũng đừng đọc bằng consistency quá yếu rồi suy ra không có command. Với LWT, việc chọn serial consistency, regular consistency, cách session/driver retry và topology ảnh hưởng khả năng quan sát kết quả.

### 14.2. Ma trận Cassandra cần đặc biệt chú ý

1. Timeout trên ghi thường nhưng sau đó một số replica thấy dữ liệu, một số chưa.
2. Retry cùng mutation dưới mức consistency chọn trước; giá trị cuối có ổn định không?
3. Timeout của LWT; tra command_id và xác minh payload_hash trên đường đọc phù hợp.
4. Hai coordinator xử lý lệnh cạnh tranh có cùng command_id; chỉ một payload được chấp nhận.
5. Counter update timeout, retry không có dedup: chứng minh bằng test rằng thiết kế này **không an toàn** để từ đó thay đổi primitive.
6. Coordinator thay đổi hoặc datacenter gián đoạn; hệ thống giữ UNKNOWN cho đến khi có bằng chứng đủ mạnh.

**Oracle của Cassandra** phải được định nghĩa cùng consistency model. Một kết quả đọc từ một replica không phản ánh đầy đủ mọi replica, và việc convergence có thể cần thời gian. Test cần tránh kỳ vọng read-after-write mạnh nếu cấu hình không cung cấp điều đó.

## 15. Neo4j: transaction commit, uniqueness và graph effect

Neo4j hỗ trợ transaction cho những thay đổi trong graph. Commit có thể đã bền vững theo cam kết hệ thống nhưng driver mất phản hồi. Một lệnh CREATE node/relationship không có khóa duy nhất có thể tạo phần tử trùng khi retry.

Mẫu bảo vệ gồm ràng buộc duy nhất trên idempotency key và receipt/effect trong **cùng graph transaction**:

~~~cypher
CREATE CONSTRAINT write_receipt_key IF NOT EXISTS
FOR (r:WriteReceipt)
REQUIRE r.operationId IS UNIQUE;
~~~

Trong một transaction nghiệp vụ:

~~~cypher
CREATE (r:WriteReceipt {
  operationId: $operationId,
  payloadHash: $payloadHash,
  state: 'COMMITTED'
})
WITH r
MATCH (a:Account {id: $accountId})
SET a.balance = a.balance + $delta
RETURN r.operationId AS operationId, a.balance AS newBalance;
~~~

**Điều kiện của ví dụ:** Account phải tồn tại; transaction cần kiểm tra có bản ghi trả về, và nếu không match thì rollback thay vì commit receipt đơn độc. Cấu hình constraint phù hợp và thiết lập transaction rõ ràng. Khi CREATE trùng operationId, phải phân biệt kết quả duplicate hợp lệ với requestHash xung đột bằng truy vấn receipt riêng; không biến mọi constraint error thành success.

Trong Java Neo4j Driver, các transaction function như executeWrite có thể được retry tự động với lỗi transient phù hợp. Vì vậy phần thân transaction function phải có khả năng chạy lại an toàn; tuyệt đối tránh gọi dịch vụ thanh toán ngoài, gửi email hoặc phát thông báo không idempotent trong callback transaction. Đẩy sự kiện ra outbox và xử lý riêng.

Với clustered deployment, bookmark/session và routing ảnh hưởng tính nhân quả của lần đọc sau commit. Test nên dùng đường đọc có causal consistency phù hợp khi xác minh receipt, thay vì đọc một follower bất kỳ rồi kết luận effect chưa tồn tại.

Các test Neo4j cần có: lost commit ACK, cạnh tranh cùng receipt key, hash conflict, transaction retry, failover, graph traversal thấy đúng một relationship/node nghiệp vụ và kiểm chứng việc readback trên session hợp lệ.

## 16. Kiểm thử đa hệ NoSQL và hiệu ứng bên ngoài

Một dịch vụ có thể ghi đơn hàng trong MongoDB, giảm cache Redis, tạo projection Neo4j và công bố event cho worker Cassandra. Trong kiến trúc này, **không có một transaction chung mặc định** cho cả bốn hệ. Timeout ở một bước không thể giải quyết bằng cách retry tất cả các bước mà không giữ danh tính nghiệp vụ.

Một luồng thực tế:

~~~text
API nhận operationId
    |
    v
MongoDB transaction: order + outbox event
    |
    v
Outbox publisher (có thể phát lặp khi timeout/ACK mất)
    |
    +-- Redis consumer: idempotent cache mutation/invalidation
    +-- Cassandra consumer: upsert/projection theo eventId/version
    +-- Neo4j consumer: update graph theo eventId/version
~~~

Trong test, thao tác API đã commit nhưng publisher không nhận ACK của broker hoặc consumer không trả kết quả phải được xử lý như **giao hàng có thể lặp**. Mỗi consumer cần nhận diện eventId, version hoặc khóa idempotency trong phạm vi effect của mình. Nếu projection cập nhật trước khi lưu dấu nhận event, timeout giữa hai bước vẫn có thể nhân đôi; thiết kế receiver phải kiểm thử theo khả năng transaction/atomicity của storage đó.

Một thao tác delete đặc biệt nguy hiểm: event cũ có thể được retry sau khi tạo bản ghi mới, làm xóa nhầm dữ liệu. Test cần kiểm tra version/fencing token/tombstone phù hợp, đặc biệt khi có thứ tự sự kiện khác nhau giữa partition, queue và database.

Không tuyên bố "exactly once end-to-end" chỉ vì broker hoặc một driver có cơ chế retry. Điều có thể chứng minh bằng test là: **một operationId chỉ có một hiệu ứng nghiệp vụ**, trong ranh giới và thời hạn đã định, với các giả định durability/ordering đã nêu.

## 17. Bộ công cụ fault injection cho integration test

Các lựa chọn có thể kết hợp:

- **Toxiproxy hoặc TCP proxy điều khiển được:** chặn kết nối, thêm latency, giới hạn bandwidth, cắt chiều phản hồi, tạo connection reset. Dùng để kiểm tra client behavior, retry và recovery.
- **Faultpoint/failpoint của chính database trong môi trường thử:** ép timeout, election, commit delay hay lỗi được hỗ trợ bởi phiên bản database đang dùng. Cần xác nhận failpoint thật sự mô phỏng giai đoạn mong muốn.
- **Testcontainers/Docker Compose:** chạy backend và proxy cô lập với dữ liệu test có thể reset được, có thể dựng replica set/cluster khi kịch bản yêu cầu.
- **Java barrier/CountDownLatch ở tầng adapter hoặc test hook:** điều khiển chính xác thời điểm "sau khi xác nhận ghi thành công tại backend, trước khi trả kết quả cho application service".
- **Kill/restart service instance:** xác minh operationId/receipt sống qua restart và việc retry từ một JVM khác không phát sinh effect thứ hai.
- **Clock control và điều khiển TTL:** tạo tình huống receipt sắp hết hạn hoặc retry vượt cửa sổ idempotency.

**Phân biệt cấp độ test:** fault tại repository wrapper sau khi database trả success chứng minh ứng dụng xử lý trường hợp ACK mất **từ adapter về service**. Muốn chứng minh driver chịu trường hợp ACK mất **từ database về driver**, cần một harness có bằng chứng backend đã áp dụng ghi và cơ chế kiểm soát đường phản hồi tương ứng. Proxy cắt kết nối ở thời điểm ngẫu nhiên không có độ chính xác để chứng minh F2.

### 17.1. Mẫu bố trí integration harness

~~~text
JUnit 5 / Spring test runner
        |
        v
Java service -- operationId / requestHash
        |
        v
Controllable proxy / fault injection barrier
        |
        v
Database container(s)
        |
        +--> Receipt/effect oracle reader
        |
        +--> Metrics, logs, traces của lần thử
~~~

Test nên định danh tài nguyên theo một **testRunId cố định** để tránh đụng dữ liệu của test khác. Test song song phải có namespace hoặc key riêng; không làm proxy/network chung của cả bộ test trở nên bất định trừ khi đó là mục tiêu kiểm thử.

## 18. Quy trình kiểm thử sau commit nhưng trước ACK

Đây là kịch bản quan trọng nhất và khó mô phỏng chính xác nhất.

**Given**

1. Backend có số dư ban đầu 1.000; operationId=op-101, requestHash=H1, delta=-200.
2. Receipt chưa tồn tại; transaction hoặc script thực hiện effect và receipt theo thiết kế.
3. Harness có điểm chặn phản hồi giữa backend/adapter và application.

**When**

1. Client gửi write request op-101.
2. Harness chờ bằng chứng commit ở backend, xác nhận receipt cho op-101 đã tồn tại và balance phù hợp.
3. Harness cắt hoặc giữ phản hồi để client thấy timeout.
4. Client chuyển operation sang UNKNOWN, không tự tạo operationId mới.
5. Client khôi phục kết nối; service đối soát và/hoặc retry cùng op-101/H1.

**Then**

1. Balance cuối là 800, không phải 600.
2. Chỉ tồn tại một receipt/effect logic cho op-101.
3. Retry trả cùng kết quả đã lưu hoặc xác nhận success từ receipt.
4. Có dấu vết một timeout/unknown nhưng operation cuối cùng được kết luận thành công.
5. Không có event/webhook/chi phí thanh toán lặp do lần retry.

Để tránh tạo test chỉ "trông như" đã thành công, hãy lưu các bằng chứng sau: operationId, attemptId, điểm fault thực tế, thời gian nhận marker commit, loại ngoại lệ client, snapshot receipt, trạng thái effect sau khi hệ ổn định và kết quả reconcile.

## 19. Kiểm thử lỗi sớm và chứng minh thất bại

Không phải mọi trường hợp UNKNOWN đều dẫn đến COMMITTED. Cần có test âm tính để chắc chắn hệ không tự trả success cho lệnh chưa thực hiện.

Ví dụ:

- **Validation fail trước gửi:** thiếu accountId, sai định dạng amount; API từ chối chắc chắn, không có effect. Không cần tạo operation UNKNOWN.
- **Ràng buộc nghiệp vụ từ chối trong transaction:** số dư không đủ; receipt có kết quả REJECTED được ghi theo thiết kế hoặc điều kiện giao dịch chứng minh rollback. Retry cùng key nhận cùng kết quả từ chối.
- **Network fail trước backend nhận byte nào:** harness chứng minh request chưa được gửi; khi hệ khôi phục, một lần retry an toàn có thể thực hiện effect đúng một lần.
- **Transaction rollback có chứng cứ:** ứng dụng chỉ đánh dấu REJECTED/FAILED khi đọc được kết quả rollback/từ chối đáng tin cậy, không suy đoán từ socket timeout.
- **Khóa idempotency trùng nhưng payload khác:** trả CONFLICT ngay cả khi lệnh gốc đã thành công và đang được replay.

Lưu ý: nếu hệ dùng cơ chế giữ receipt cho cả yêu cầu bị từ chối, phải phân biệt rejection có tính ổn định (ví dụ requestHash sai quy tắc) với từ chối tạm thời có thể thay đổi khi dữ liệu nguồn đổi. Chính sách đó quyết định việc client có được tạo một **ý định mới** với operationId mới hay không.

## 20. Retry đồng thời, nhiều instance và tình huống cạnh tranh

Một lỗi đơn lẻ ít khi bộc lộ race condition. Các trường hợp quan trọng:

1. Một request bị timeout, client tự retry đồng thời với job reconcile.
2. Hai service instance nhận cùng operationId sau retry qua load balancer.
3. Worker bị restart trong lúc retry; worker mới nhận lại operationId cũ.
4. Hai payload khác nhau dùng chung operationId vì client sinh ID sai.
5. Một retry cũ đến sau khi operation đã bị hủy/thay thế bằng một version mới.
6. Replica hoặc cache trả receipt cũ trong khi một transaction đang commit.

Chạy các case qua nhiều JVM; thêm barrier để ép hai lời gọi cùng đến điểm kiểm tra receipt gần như đồng thời. Kiểm thử phải thấy ràng buộc thật từ backend (unique key, CAS, LWT hoặc transaction), không phụ thuộc vào synchronized hay lock trong một service instance.

Nếu có khả năng phát sinh hai intent khác nhau cho cùng aggregate, cần thêm **aggregate version, expectedVersion hoặc fencing token**. Idempotency key giải quyết *lặp cùng một ý định*; nó không tự giải quyết *hai ý định hợp lệ cạnh tranh*.

## 21. TTL, retention và retry đến muộn

Receipt không thể bị xóa trước khi mọi retry còn được cho phép mà không làm mở lại nguy cơ thực thi lặp.

Thử nghiệm nên đặt:

- Thời gian giữ receipt T.
- Thời hạn client được retry R.
- Độ trễ lớn nhất của hàng đợi/job replay Q.
- Độ trễ đối soát và khoảng gián đoạn dự kiến D.

Về mặt thiết kế, T phải đủ bao phủ **các cửa sổ có thể tái gửi hợp lệ**, cộng biên an toàn theo hợp đồng vận hành. Nếu T nhỏ hơn R hoặc Q, test có thể tái hiện một lệnh đã xử lý bị áp dụng lại sau expiry.

Trường hợp không thể giữ receipt mãi mãi, cần quy tắc rõ: retry quá muộn bị từ chối kèm yêu cầu kiểm tra trạng thái qua khóa nghiệp vụ khác, hoặc có một cơ chế tombstone/history bền vững đủ để ngăn tái xử lý. Chỉ tăng TTL không giải quyết triệt để vấn đề nếu Redis eviction, mất dữ liệu do failover, restore backup hoặc xóa dữ liệu không đồng bộ cũng có thể xóa receipt.

### 21.1. Restore và replay

Kiểm thử khôi phục từ backup tại mốc trước/sau commit. Nếu khôi phục dữ liệu nghiệp vụ nhưng thiếu receipt tương ứng, lần retry có thể tạo effect thứ hai. Ngược lại, restore receipt mà thiếu effect có thể khiến hệ trả success giả. Phải kiểm tra **tính nhất quán của bộ đôi effect–receipt** trong kế hoạch backup/restore và migration.

## 22. Timeout của tầng Java và cách viết assertion

Trong ứng dụng Java, timeout có thể đến từ:

| Tầng | Ví dụ | Ý nghĩa khi xảy ra |
| --- | --- | --- |
| Pool acquisition | Chờ lấy kết nối quá hạn | Có thể chưa gửi; cần bằng chứng, không suy diễn |
| Connection establishment/server selection | Không chọn được node/kết nối | Có thể chưa thực thi lệnh mới, nhưng phải phân biệt với retry bên trong driver |
| Socket/read timeout | Chờ phản hồi sau khi gửi | Kết quả ghi có thể UNKNOWN |
| Operation/deadline timeout | Hết tổng thời gian theo client/driver | Có thể đã ghi, đang chạy hoặc đã bị hủy tùy hệ |
| Write concern/consistency timeout | Chờ mức ACK yêu cầu | Một phần hoặc toàn bộ effect có thể đã tồn tại |
| Transaction commit timeout | Kết quả commit không rõ | Cần quy trình xác minh/retry commit và receipt |
| API gateway/HTTP client timeout | Người dùng không nhận kết quả | Backend có thể đã xác nhận và lưu kết quả |

Một bài test sai thường như sau:

~~~java
// Test chưa đủ: mock ném timeout trước khi thao tác với backend.
when(repository.save(any())).thenThrow(new RuntimeException("timeout"));
assertThrows(RuntimeException.class, () -> service.createOrder(command));
~~~

Test này chỉ kiểm tra đường xử lý ngoại lệ; nó không chứng minh trạng thái data đã commit rồi mất ACK. Một test tốt hơn cần xác minh **ít nhất bốn quan sát**:

~~~text
assert(clientSawTimeoutOrUnknown);
assert(oracleShowsExpectedCommittedEffect);
assert(retryUsesSameOperationIdAndHash);
assert(afterRetryExactlyOneBusinessEffectRemains);
~~~

Những assertion trên là pseudocode yêu cầu, không phải API JUnit có sẵn. Khi tích hợp cần thay bằng phép đọc receipt/effect, test instrumentation và các assertion cụ thể. Nếu lần ghi không thực sự commit, bài test F2 phải báo không đủ bằng chứng thay vì vẫn PASS do thấy timeout.

## 23. Thời hạn chờ và test không được treo vô hạn

Một kịch bản fault injection thường cần chờ replica, election, container hay job reconcile. Không nên dùng Thread.sleep cố định rồi khẳng định luôn thành công:

- Chờ một điều kiện có thể quan sát, ví dụ receipt xuất hiện trên đường đọc được lựa chọn; giới hạn deadline.
- Chỉ kết luận sau khi backend có đủ thời gian hội tụ theo thỏa thuận kiểm thử.
- Nếu hết deadline, trả kết quả test **FAILED/INCONCLUSIVE** với bằng chứng thay vì vô hạn chờ hoặc tự coi "không tìm thấy" là "chưa ghi".
- Dùng đồng hồ đơn điệu cho elapsed time; tách thời gian nghiệp vụ trong database khỏi đồng hồ của test runner.
- Reset proxy/failpoint trong finally hoặc teardown của test để không làm nhiễm test kế tiếp.
- Ghi rõ độ trễ bơm lỗi, timeout client và deadline oracle; tránh flaky test do timeout ngắn hơn thời gian startup.

Ví dụ các phase có deadline riêng: dựng DB, chờ sẵn sàng, thực thi đến barrier, kích hoạt fault, quan sát timeout, kiểm tra receipt, retry và xác minh effect. Test runner nên báo phase nào thất bại để biết lỗi nằm ở ứng dụng hay ở harness.

## 24. Quan sát trong môi trường thử và môi trường thật

Để debug unknown outcome, nên lưu bản ghi có cấu trúc ở ranh giới API, adapter và reconciliation:

~~~text
event=nosql_write_unknown
db_system=mongodb
operation=decrement_inventory
operation_id=op-101
attempt_id=a-2
exception_category=socket_timeout
resolution_state=UNKNOWN
reconcile_due_at=...
~~~

**Bảo mật:** operation_id chỉ được log khi phù hợp chính sách; không ghi raw payload, payment token, mật khẩu hoặc khóa Redis vào logs. Có thể dùng định danh nội bộ/trace_id để tìm lại thao tác. Tránh đưa operationId, accountId, requestId hay exception message vào **nhãn metrics**, vì sẽ tạo cardinality rất lớn.

Gợi ý metric có label hữu hạn:

| Metric | Kiểu | Nhãn được giới hạn | Dùng để |
| --- | --- | --- | --- |
| nosql_write_attempts_total | counter | db_system, operation, outcome_category | Tần suất success/timeout/rejected |
| nosql_write_unknown_total | counter | db_system, operation | Theo dõi số UNKNOWN phát sinh |
| nosql_write_reconciliation_total | counter | db_system, result_category | Kết quả đối soát: committed, rejected, unresolved |
| nosql_write_unknown_pending | gauge | db_system, operation | Số operation chưa có kết luận |
| nosql_write_resolution_duration_seconds | histogram | db_system, operation | Độ trễ từ UNKNOWN đến kết luận |
| nosql_write_idempotency_replay_total | counter | db_system, operation | Theo dõi retry đã được dedupe |

Khi xét SLO, phân biệt **độ trễ xác nhận cho client** và **độ trễ hoàn thành nghiệp vụ**. Một yêu cầu có thể có kết quả commit nhanh nhưng client phải đối soát nhiều giây; cả hai trải nghiệm đều cần được thể hiện.

Một dashboard hữu ích thường trả lời: UNKNOWN tăng từ khi nào, tỉ lệ reconcile thành công, oldest unresolved age, số retry mỗi operation, khả năng failover và số lỗi hash conflict. Dùng label kết quả thuộc enum hữu hạn; không chia nhóm theo operationId.

## 25. Ma trận tích hợp theo hệ lưu trữ

| Phép thử | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Timeout sau ghi và mất ACK | Transaction/unique receipt + effect | Lua với effect và receipt trong một cập nhật dữ liệu nguyên tử | LWT hoặc mô hình write có key ổn định | Graph transaction + unique receipt |
| Retry cùng key | Đọc receipt, so hash, không cập nhật lần hai | Script replay code | Kiểm tra command_id/điều kiện đã ghi | Constraint + read receipt |
| Hai retry đồng thời | Unique index/transaction | Atomic script ở cùng slot | LWT và ranh giới partition | Unique constraint/transaction |
| Timeout lúc commit/ACK | Error label, write concern, failover | Connection reset/replication/persistence | Write timeout/CL/LWT | Commit unknown, managed retry |
| Đọc lại để kết luận | Read concern/primary/majority theo kiến trúc | Redis state/durability phù hợp | CL/serial CL theo mô hình | Session/bookmark/cluster routing |
| Điểm dễ sai | Retry toàn transaction và phát side effect hai lần | INCRBY không dedup; TTL/eviction receipt | Counter retry; receipt và effect khác partition | CREATE không constraint; callback chứa side effect ngoài |

**Không mặc định cùng một cách đối soát có giá trị cho cả bốn hệ.** Các primitive khác nhau về atomicity, visibility, durability và cơ chế retry. Mỗi adapter phải chứng minh các bất biến chung bằng oracle phù hợp với chính hệ đó.

## 26. Những lỗi thiết kế thường bị bỏ sót

1. **Coi timeout là rollback:** server có thể đã commit; retry tạo effect thứ hai.
2. **Mỗi retry dùng UUID mới:** vô hiệu hóa cơ chế dedupe; lỗi tồn tại dù database có unique key trên UUID.
3. **Receipt ghi sau effect, tách transaction:** timeout ở giữa cho phép effect lặp.
4. **Receipt ghi trước effect, không có quy trình phục hồi:** service đánh dấu đã xử lý dù tác động chưa xảy ra.
5. **Chỉ lưu processed=true:** không phát hiện cùng key khác payload; không thể trả kết quả cũ.
6. **Dựa hoàn toàn vào local lock/cache:** instance khác có thể xử lý song song.
7. **Đọc cache hoặc replica chậm để chứng minh không commit:** nhận định sai khi visibility trễ.
8. **Retry cả callback transaction có hiệu ứng ngoài:** email, API thanh toán, Kafka publish có thể chạy nhiều lần.
9. **Mặc định Redis script nguyên tử nghĩa là chống mất dữ liệu:** atomicity khác durability/replication.
10. **Dùng Cassandra counter cho lệnh cần exactly-once logic mà không có ledger thích hợp:** retry increment có thể nhân đôi.
11. **Unique receipt tồn tại nhưng effect không cùng tính nguyên tử:** chống duplicate receipt chưa chống duplicate effect.
12. **Receipt TTL ngắn hơn cửa sổ retry:** lệnh cũ được coi là mới.
13. **Test bằng exception mock mà không quan sát backend:** không chứng minh unknown-after-commit.
14. **Gom tất cả lỗi thành UNKNOWN:** che mất validation/conflict rõ ràng và làm tắc reconciliation queue.
15. **Đối soát không có deadline/escalation:** UNKNOWN bị treo mãi mà không ai sở hữu.
16. **Ghi operationId vào label metrics:** tạo high-cardinality và tăng chi phí vận hành.

## 27. Bài thực hành tổng hợp: dịch vụ đặt hàng đa hệ

**Bối cảnh:** Java Order Service nhận POST /orders với header Idempotency-Key; lưu order và outbox event vào MongoDB, worker tiêu thụ event để cập nhật Redis cache và projection Cassandra/Neo4j. Một client có thể timeout tại gateway, một worker có thể timeout khi cập nhật projection.

**Yêu cầu 1 — Thiết kế API.** Định nghĩa operationId, requestHash, resultRef; trạng thái trả về trong success, conflict và unknown. Bảo đảm client gửi lại cùng ý định không tạo order mới.

**Yêu cầu 2 — Bảo vệ ghi chính.** Dùng transaction MongoDB để lưu order, receipt và outbox trong cùng ranh giới nguyên tử. Tạo unique key phù hợp; quy định cách retry và tra receipt khi commit result unknown.

**Yêu cầu 3 — Bảo vệ downstream.** Mỗi consumer dùng eventId/aggregateVersion ổn định. Redis dùng upsert/invalidate theo cơ chế không nhân đôi tác động; Cassandra và Neo4j dùng receipt/version hoặc phép ghi điều kiện phù hợp. Định nghĩa cách chống event cũ ghi đè version mới.

**Yêu cầu 4 — Tạo lỗi.** Bơm F0, F2, F4, F6 và F7; test đồng thời cùng idempotency key, hash conflict, mất ACK của worker và failover ở storage chính.

**Yêu cầu 5 — Thu thập bằng chứng.** Với từng case lưu thời điểm fault, client response, receipt, số order, outbox event, snapshot projection sau khi hội tụ, số effect tại từng consumer và kết luận.

### 27.1. Ví dụ bảng kỳ vọng

| Case | Client quan sát | Trạng thái cần chứng minh | Kết luận |
| --- | --- | --- | --- |
| A. Request chưa tới MongoDB | Timeout | Không receipt, không order | Retry với cùng key tạo đúng một order |
| B. MongoDB commit rồi mất ACK | Timeout/UNKNOWN | Có một receipt, order, outbox | Retry trả order cũ, không tạo mới |
| C. Hai POST cùng key/hash | Một hoặc cả hai phải chờ/đối soát | Một order, một receipt, một outbox logic | Cả hai cùng nhận resultRef khi hoàn tất |
| D. Cùng key khác hash | CONFLICT cho lệnh không khớp | Order giữ nguyên payload ban đầu | Không tạo order khác |
| E. Worker Redis mất ACK | Timeout | Mutation theo eventId tối đa một effect logic | Replay hội tụ đúng |
| F. Replay event cũ sau event mới | Có thể nhận lại event | Projection giữ version mới hơn | Không rollback trạng thái |
| G. Mất backend nhiều phút | UNKNOWN | Operation giữ trong queue và có người chịu trách nhiệm | Không báo success/failed giả |
| H. Receipt hết hạn | Retry rất muộn | Không phát thêm effect ngoài chính sách | Từ chối hoặc đối soát qua nguồn bền |

### 27.2. Tiêu chí nghiệm thu

- Cùng một operationId/hash chỉ có **một lần tác động nghiệp vụ** trong phạm vi giao thức đã công bố, kể cả sau timeout và restart.
- Payload khác trên cùng key bị từ chối và được log/audit có kiểm soát.
- Không có câu trả lời thành công giả khi receipt và effect không khớp.
- UNKNOWN có trạng thái bền vững, có thể tra cứu và được đối soát hoặc escalated trong deadline.
- Các projection downstream hội tụ về cùng version hợp lệ, không bị event cũ ghi đè.
- Hệ thống không tạo retry storm khi database chậm; tài nguyên và thời hạn được kiểm soát.
- Test có bằng chứng cho **điểm fault thực sự**, trạng thái backend và kết quả retry, thay vì chỉ nhìn exception.

## 28. Câu hỏi tự kiểm tra

1. Nếu MongoDB báo socket timeout, vì sao không được trả "đơn hàng chưa được lưu" ngay lập tức?
2. Vì sao idempotencyKey phải giữ nguyên qua tất cả attempts và phải so sánh cả requestHash?
3. Ghi receipt trước effect và ghi receipt sau effect đều có thể sai trong trường hợp nào? Cách giải quyết tổng quát là gì?
4. Nếu Redis EVAL đã trả kết quả nhưng phản hồi mất, phép thử lại phải thỏa điều kiện gì để không tăng counter hai lần?
5. Vì sao TTL receipt 10 phút có thể nguy hiểm nếu queue retry còn chứa message từ một giờ trước?
6. Với Cassandra, điều gì khác biệt giữa upsert cùng primary key và increment một counter khi retry?
7. Nếu Neo4j transaction function bị driver chạy lại, việc gọi email trong callback có an toàn không?
8. Proxy gây timeout ngẫu nhiên có đủ chứng minh kịch bản mất ACK **sau khi commit** không? Cần thêm bằng chứng nào?
9. Một lần đọc replica trả "không tìm thấy" có đủ chứng minh lệnh ghi trước đó thất bại không?
10. Sau khi service restart, điều gì đảm bảo một worker khác vẫn nhận diện được operationId đã xử lý?
11. Một operation có thể đã thành công trong database nhưng vẫn UNKNOWN ở API trong những trường hợp nào?
12. Cần đo những metric nào để xác định số lệnh UNKNOWN đang tồn đọng và thời gian giải quyết?

**Gợi ý đáp án:** (1) timeout chỉ chứng minh thiếu phản hồi; (2) cùng key nhận diện một ý định, hash chặn tái sử dụng sai; (3) cần transaction nguyên tử hoặc state machine/đối soát có thể phục hồi; (4) receipt cùng ranh giới atomic, cùng key/hash; (5) sau expiry lệnh cũ có thể bị áp dụng lại; (6) upsert có thể hội tụ về giá trị cũ, counter thay đổi thêm; (7) không, side effect ngoài transaction có thể bị gọi lặp; (8) chưa đủ, cần marker commit/backend oracle và thời điểm cắt phản hồi; (9) không, tùy consistency/visibility; (10) receipt bền vững tại backend và scope đúng; (11) mất ACK, commit result unknown, đọc không tin cậy; (12) total UNKNOWN, pending gauge, oldest age, reconciliation result/rate/latency và retry count.

## 29. Checklist dùng khi thiết kế và review test

- [ ] OperationId được tạo theo ý định nghiệp vụ và giữ nguyên qua retry, reconnect, restart.
- [ ] requestHash bao phủ đúng nội dung có ảnh hưởng đến effect; cùng key khác hash trả conflict.
- [ ] Ranh giới nguyên tử giữa receipt và effect được nêu rõ hoặc có state machine phục hồi tương ứng.
- [ ] Đã xác định mức xác nhận/durability/consistency áp dụng cho từng NoSQL store.
- [ ] Test có cả before-send failure và after-commit lost ACK.
- [ ] Oracle đo được số effect nghiệp vụ; không dùng exception client làm bằng chứng duy nhất.
- [ ] Đã test retry tuần tự, retry đồng thời, multi-instance và worker restart.
- [ ] Đã test commit ambiguity, failover và readback theo đường đọc đủ tin cậy.
- [ ] Không có retry vô hạn; có backoff, jitter, deadline và escalation.
- [ ] Receipt retention đủ bao phủ replay window và kế hoạch restore.
- [ ] Hiệu ứng ở Redis/Cassandra/Neo4j và hệ ngoài có cơ chế chống xử lý lặp phù hợp.
- [ ] Logs, metrics, traces phản ánh UNKNOWN và reconciliation, tránh nhãn ID có cardinality cao.
- [ ] Test harness chứng minh được điểm fault, đóng/reset proxy sau test và lưu bằng chứng để debug.

## 30. Kết luận

Timeout khi ghi chỉ nói rằng **bên gọi không nhận được câu trả lời trong thời gian chờ**. Việc dữ liệu đã được áp dụng, commit, nhân bản và hiển thị hay chưa là một câu hỏi riêng, phụ thuộc primitive và mô hình nhất quán của MongoDB, Redis, Cassandra hoặc Neo4j. Vì vậy, bài kiểm thử tốt phải cố tình tạo được tình huống **ghi thành công nhưng mất phản hồi**, quan sát sự thật tại backend, rồi chứng minh retry với cùng operationId không gây tác động lần hai.

Một thiết kế có thể vận hành tin cậy thường kết hợp **idempotency key ổn định, requestHash, ranh giới nguyên tử giữa receipt và effect, quy trình đối soát có giới hạn, cùng fault injection có bằng chứng**. Đó là cơ sở để ứng dụng Java xử lý kết quả ghi chưa xác định mà vẫn bảo vệ bất biến nghiệp vụ trong hệ thống NoSQL phân tán.
