# Biểu diễn nhiều loại giao dịch bằng record và sealed type

## Mục tiêu bài thực hành

Một hệ thống ví điện tử phải xử lý nhiều giao dịch: **nạp tiền**, **rút tiền**, **chuyển tiền giữa hai tài khoản** và **hoàn lại một phần hoặc toàn bộ khoản chuyển trước đó**. Nếu tất cả được nhét vào một class lớn chứa những trường tùy chọn như `sender?`, `receiver?`, `originalTransferId?` và `fee?`, code sẽ có rất nhiều trạng thái không có nghĩa: “nạp tiền nhưng có người gửi”, “chuyển tiền không có người nhận”, “hoàn tiền không tham chiếu giao dịch gốc”.

Lab này dùng **Java 17 record** và **sealed interface** để biểu diễn rõ từng loại dữ liệu hợp lệ. Ta triển khai một **lõi biến đổi thuần** nhận trạng thái tài khoản cùng giao dịch, trả trạng thái mới hoặc từ chối, không ghi đè snapshot cũ. Kết quả sẽ được kiểm tra bằng một kịch bản cố định và nhiều trường hợp lỗi.

Đây là bài thực hành của chương **Bài thực hành** trong module **Data Oriented Programming (DOP)**: khai báo hợp đồng dữ liệu, giới hạn trạng thái có thể biểu diễn, giảm sự lan truyền của mutation, tách **kiểu giao dịch** khỏi **cách xử lý**, rồi mới cân nhắc tối ưu layout, cache, ECS, batch hay SIMD. `record`/`sealed` giúp tính rõ ràng của mô hình; chúng **không tự tối ưu RAM hay đảm bảo bất biến sâu** nếu các thành phần còn mutable.

### Sau lab, bạn sẽ làm được

1. Mô hình hóa một *sum type* bằng `sealed interface Transaction permits ...` và các biến thể là `record`.
2. Dùng *value types* `TxId`, `AccountId` và kiểu thời gian `Instant` để tránh nhập nhằng chuỗi.
3. Đặt ràng buộc ngay trong **compact canonical constructor**: ID hợp lệ, lượng tiền dương, tài khoản nguồn khác đích, thời điểm không null.
4. Xử lý dữ liệu theo loại bằng `instanceof` pattern matching trong Java 17, tránh dựa vào chuỗi `type` + ép kiểu không an toàn.
5. Biểu diễn số tiền VND nguyên bằng `long` với `Math.addExact`/`subtractExact` để phát hiện tràn.
6. Viết reducer `apply(before, tx) → ApplyResult` tạo `Ledger` mới và các `JournalEntry`.
7. Kiểm tra không âm ở mỗi tài khoản, bảo toàn tổng tiền của giao dịch nội bộ, idempotency theo ID và giới hạn hoàn tiền.
8. Chạy một kịch bản nhiều giao dịch với kết quả tính tay, kiểm tra rollback logic của thao tác bị từ chối.
9. Hiểu giới hạn của phiên bản minh họa: không có DB transaction, giao thức phân tán, bảo mật hay concurrency thực.
10. Đề xuất mở rộng sang ingestion JSON an toàn, kiểm thử property-based, batch/SoA, lưu trữ và benchmark có kiểm soát.

> **Công cụ:** JDK 17 hoặc mới hơn, terminal và một trình soạn thảo. Dùng **một file `TransactionLab.java`** để biên dịch dễ dàng. Toàn bộ code minh họa là Java chuẩn, không cần thư viện bên ngoài. Không dùng `switch` pattern matching trên sealed types vì **Java 17 yêu cầu preview** cho hình thức đó; ví dụ dùng `instanceof` pattern matching đã ổn định trong Java 17.

## 1. Đề bài và hợp đồng nghiệp vụ

Hệ thống có ba tài khoản:

| ID | Chủ thể | Số dư mở đầu |
| --- | --- | ---: |
| `alice` | Người mua | 0 VND |
| `merchant` | Người bán | 0 VND |
| `bob` | Người nhận chuyển tiền | 0 VND |

Có bốn loại giao dịch:

| Loại | Trường đặc thù | Thay đổi số dư |
| --- | --- | --- |
| **TopUp** | `account` | `account += amount`; tiền vào ví từ bên ngoài |
| **CashOut** | `account` | `account -= amount`; tiền rời hệ ví |
| **Transfer** | `from`, `to` | `from -= amount`; `to += amount` |
| **Refund** | `originalTransferId`, `merchant`, `customer` | Hoàn tiền từ người đã nhận giao dịch gốc về người đã gửi |

**Hợp đồng dành riêng cho lab:**

- Mỗi giao dịch có `TxId`, `occurredAt` và `amountVnd > 0`.
- Tài khoản của hai phía giao dịch nội bộ phải **khác nhau** và phải đã đăng ký trong `Ledger`.
- Không cho phép số dư ví âm; nếu thiếu tiền, **toàn bộ giao dịch bị từ chối**.
- `Refund` chỉ tham chiếu một `Transfer` **đã được áp dụng**, trả tiền từ `transfer.to` về `transfer.from`.
- Tổng hoàn tiền của cùng `Transfer` không được vượt số tiền chuyển gốc; cho phép **hoàn từng phần**.
- Thời điểm hoàn tiền không được sớm hơn thời điểm chuyển gốc theo dữ liệu giao dịch được nhận.
- Cùng `TxId` và cùng toàn bộ payload được áp dụng lặp lại là **no-op idempotent**; cùng ID với payload khác là **lỗi xung đột**.
- Tất cả số dư, tổng hoàn và các thao tác cộng số tiền phải được kiểm tra tràn `long`.
- Các dữ liệu đầu vào được coi là đã vượt qua kiểm tra xác thực/ủy quyền ở lớp biên; code lab **chưa** xây authentication, tenant isolation, thuế, phí hoặc xử lý tiền tệ khác VND.

**Quan trọng:** `TopUp` và `CashOut` tương tác với **bên ngoài** hệ ví, nên tổng số dư các ví có thể tăng/giảm hợp lệ. `Transfer` và `Refund` là nội bộ nên tổng delta của chúng phải bằng 0. Đây là **mô hình số dư ví tối giản**, không phải hệ kế toán double-entry hoàn chỉnh với tài khoản đối ứng ở ngân hàng.

### Kịch bản tính tay

| Bước | Giao dịch | alice | merchant | bob |
| --- | --- | ---: | ---: | ---: |
| Mở đầu | Ba số dư bằng 0 | 0 | 0 | 0 |
| 1 | TopUp Alice +300.000 | 300.000 | 0 | 0 |
| 2 | Transfer Alice → merchant 120.000 | 180.000 | 120.000 | 0 |
| 3 | Refund merchant → Alice 30.000 từ giao dịch bước 2 | 210.000 | 90.000 | 0 |
| 4 | Transfer Alice → Bob 50.000 | 160.000 | 90.000 | 50.000 |
| 5 | CashOut Bob 10.000 | 160.000 | 90.000 | 40.000 |

Kết quả cần kiểm chứng:

\[
\begin{aligned}
\operatorname{balance}(\text{alice}) &=160{,}000,\\
\operatorname{balance}(\text{merchant}) &=90{,}000,\\
\operatorname{balance}(\text{bob}) &=40{,}000,\\
\sum \operatorname{balance} &=290{,}000.
\end{aligned}
\]

Tổng cuối `290.000 = 300.000 TopUp − 10.000 CashOut`. Những lần chuyển và hoàn tiền chỉ dịch chuyển giữa các ví. Tổng đã hoàn của `TX-002` là `30.000`; giới hạn hoàn còn lại là `90.000`.

## 2. Vì sao nên dùng sealed type thay cho một record “nhiều nullable field”?

Một mô hình dễ sai:

~~~java
// Chỉ là ví dụ phản diện, KHÔNG dùng cho lời giải.
record UnsafeTransaction(
    String type,
    String id,
    String from,            // null với top-up?
    String to,              // null với cash-out?
    String originalId,      // null trừ refund?
    Long amountVnd
) { }
~~~

Cấu trúc này cho phép tạo ra tổ hợp không có ý nghĩa, ví dụ `type="TOP_UP"` mà `from="alice"`, `to="bob"`, `originalId="other"` hoặc `amountVnd=null`. Hệ thống phải lặp lại rất nhiều `if/null-check` tại các điểm sử dụng.

Thay vào đó:

~~~mermaid
classDiagram
    class Transaction {
      <<sealed interface>>
      +id() TxId
      +amountVnd() long
      +occurredAt() Instant
    }
    class TopUp {
      +account AccountId
    }
    class CashOut {
      +account AccountId
    }
    class Transfer {
      +from AccountId
      +to AccountId
    }
    class Refund {
      +originalTransferId TxId
      +merchant AccountId
      +customer AccountId
    }
    Transaction <|.. TopUp
    Transaction <|.. CashOut
    Transaction <|.. Transfer
    Transaction <|.. Refund
~~~

**`sealed` đóng tập biến thể được phép tại biên định nghĩa type** (trừ khi một subtype được khai báo theo khả năng mở rộng cho phép). Trong lab, cả bốn subtype là `record` và vì vậy là `final`. Ta có thể viết business logic theo từng biến thể. Mỗi constructor chỉ yêu cầu **những trường có ý nghĩa** với chính loại giao dịch.

**Phân biệt:** `sealed` không cấm caller gửi JSON có `kind="unknown"`; dữ liệu ngoài phải được parse/validate trước khi tạo một subtype hợp lệ. Cũng không có nghĩa mọi quy tắc nghiệp vụ, như “hoàn không quá số tiền đã trả”, đều có thể kiểm tra chỉ ở constructor: quy tắc đó cần **trạng thái trước**.

## 3. Chuẩn bị môi trường và cách chạy

Tạo một thư mục thực hành riêng do bạn quản lý và một file `TransactionLab.java`. Dán **toàn bộ mã ở mục 4** vào file. Các lệnh minh họa:

~~~text
javac --release 17 TransactionLab.java
java TransactionLab
~~~

Nếu công cụ đã dùng Java 17 nhưng `javac` hoặc `java` khác phiên bản trong `PATH`, cần kiểm tra `java -version` và `javac -version` bằng terminal của bạn. Nếu dùng IDE, cấu hình source/language level **17**.

**Không cần** Maven, Gradle, JUnit hoặc chạy thử nghiệm đa luồng cho bản cơ bản. Dùng `AssertionError` tự viết trong chương trình để đảm bảo test được thực hiện ngay cả khi Java chạy **không bật `-ea`**.

### Checklist trước khi dán mã

- File có tên `TransactionLab.java`, chỉ `TransactionLab` là class `public`.
- JDK hỗ trợ `record`, `sealed`, `instanceof` pattern matching (Java 17).
- Không bật preview để làm cho code chạy: lab cố ý không dùng tính năng preview.
- Không đổi `amountVnd` thành `double` hoặc `float`.
- Khi kiểm thử dữ liệu sai, không bỏ `Math.addExact`/`subtractExact` cho “chạy xanh”.
- Không trộn các đoạn phản diện `UnsafeTransaction` vào file chạy nếu tên trùng hoặc chúng không phải lời giải.

## 4. Mã Java 17 đầy đủ: TransactionLab.java

Dưới đây là **một chương trình tự chứa** gồm: value types, sealed transaction hierarchy, ledger state bất biến, chuyển đổi thuần và kịch bản kiểm thử.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

// 1. Typed IDs: không lẫn TxId với AccountId.
record TxId(String value) {
    public TxId {
        if (value == null || value.isBlank()
                || !value.equals(value.trim())) {
            throw new IllegalArgumentException("TxId không hợp lệ");
        }
    }
}

record AccountId(String value) {
    public AccountId {
        if (value == null || value.isBlank()
                || !value.equals(value.trim())) {
            throw new IllegalArgumentException("AccountId không hợp lệ");
        }
    }
}

// 2. Hợp đồng chung và đúng bốn loại giao dịch.
sealed interface Transaction
        permits TopUp, CashOut, Transfer, Refund {
    TxId id();
    long amountVnd();
    Instant occurredAt();
}

final class Checks {
    private Checks() { }

    static void base(TxId id, long amountVnd, Instant occurredAt) {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(occurredAt, "occurredAt");
        if (amountVnd <= 0L) {
            throw new IllegalArgumentException("amountVnd phải > 0");
        }
    }

    static void distinct(AccountId from, AccountId to) {
        Objects.requireNonNull(from, "from");
        Objects.requireNonNull(to, "to");
        if (from.equals(to)) {
            throw new IllegalArgumentException(
                "Hai tài khoản phải khác nhau"
            );
        }
    }
}

record TopUp(
    TxId id,
    AccountId account,
    long amountVnd,
    Instant occurredAt
) implements Transaction {
    public TopUp {
        Checks.base(id, amountVnd, occurredAt);
        Objects.requireNonNull(account, "account");
    }
}

record CashOut(
    TxId id,
    AccountId account,
    long amountVnd,
    Instant occurredAt
) implements Transaction {
    public CashOut {
        Checks.base(id, amountVnd, occurredAt);
        Objects.requireNonNull(account, "account");
    }
}

record Transfer(
    TxId id,
    AccountId from,
    AccountId to,
    long amountVnd,
    Instant occurredAt
) implements Transaction {
    public Transfer {
        Checks.base(id, amountVnd, occurredAt);
        Checks.distinct(from, to);
    }
}

record Refund(
    TxId id,
    TxId originalTransferId,
    AccountId merchant,
    AccountId customer,
    long amountVnd,
    Instant occurredAt
) implements Transaction {
    public Refund {
        Checks.base(id, amountVnd, occurredAt);
        Objects.requireNonNull(
            originalTransferId, "originalTransferId"
        );
        Checks.distinct(merchant, customer);
        if (id.equals(originalTransferId)) {
            throw new IllegalArgumentException(
                "Refund ID không thể là ID của transfer gốc"
            );
        }
    }
}

// 3. Đầu ra kiểm toán: delta có thể âm hoặc dương.
record JournalEntry(
    TxId transactionId,
    AccountId account,
    long deltaVnd
) {
    public JournalEntry {
        Objects.requireNonNull(transactionId, "transactionId");
        Objects.requireNonNull(account, "account");
        if (deltaVnd == 0L) {
            throw new IllegalArgumentException("deltaVnd = 0");
        }
    }
}

// 4. Snapshot của ví, không lộ Map mutable từ caller.
record Ledger(
    Map<AccountId, Long> balances,
    Map<TxId, Transaction> processed,
    Map<TxId, Long> refundedByTransfer
) {
    public Ledger {
        balances = Map.copyOf(
            Objects.requireNonNull(balances, "balances")
        );
        processed = Map.copyOf(
            Objects.requireNonNull(processed, "processed")
        );
        refundedByTransfer = Map.copyOf(
            Objects.requireNonNull(
                refundedByTransfer, "refundedByTransfer"
            )
        );

        for (var e : balances.entrySet()) {
            if (e.getValue() < 0L) {
                throw new IllegalArgumentException(
                    "Số dư không được âm"
                );
            }
        }

        for (var e : processed.entrySet()) {
            if (!e.getKey().equals(e.getValue().id())) {
                throw new IllegalArgumentException(
                    "Khóa processed không khớp TxId"
                );
            }
        }

        for (var e : refundedByTransfer.entrySet()) {
            Transaction original = processed.get(e.getKey());
            if (!(original instanceof Transfer transfer)
                    || e.getValue() < 0L
                    || e.getValue() > transfer.amountVnd()) {
                throw new IllegalArgumentException(
                    "Thông tin tổng hoàn tiền không hợp lệ"
                );
            }
        }
    }

    static Ledger empty(AccountId... accounts) {
        Map<AccountId, Long> initial = new HashMap<>();
        for (AccountId id : accounts) {
            Objects.requireNonNull(id, "account");
            if (initial.putIfAbsent(id, 0L) != null) {
                throw new IllegalArgumentException("Trùng account");
            }
        }
        return new Ledger(initial, Map.of(), Map.of());
    }
}

// 5. Kết quả một lần áp dụng, không có side effect I/O.
record ApplyResult(
    Ledger ledger,
    List<JournalEntry> journal,
    boolean applied
) {
    public ApplyResult {
        Objects.requireNonNull(ledger, "ledger");
        journal = List.copyOf(
            Objects.requireNonNull(journal, "journal")
        );
        if (!applied && !journal.isEmpty()) {
            throw new IllegalArgumentException(
                "No-op không được sinh journal"
            );
        }
    }
}

final class Engine {
    private Engine() { }

    // Xác định delta theo biến thể, không dùng string type.
    private static List<JournalEntry> entriesFor(
        Ledger before, Transaction transaction
    ) {
        if (transaction instanceof TopUp x) {
            return List.of(
                new JournalEntry(x.id(), x.account(), x.amountVnd())
            );
        }

        if (transaction instanceof CashOut x) {
            return List.of(
                new JournalEntry(x.id(), x.account(), -x.amountVnd())
            );
        }

        if (transaction instanceof Transfer x) {
            return List.of(
                new JournalEntry(x.id(), x.from(), -x.amountVnd()),
                new JournalEntry(x.id(), x.to(), x.amountVnd())
            );
        }

        if (transaction instanceof Refund x) {
            Transaction existing =
                before.processed().get(x.originalTransferId());

            if (!(existing instanceof Transfer original)) {
                throw new IllegalArgumentException(
                    "Giao dịch gốc không phải transfer đã áp dụng"
                );
            }

            if (!x.merchant().equals(original.to())
                    || !x.customer().equals(original.from())) {
                throw new IllegalArgumentException(
                    "Refund không đảo đúng chiều transfer gốc"
                );
            }

            if (x.occurredAt().isBefore(original.occurredAt())) {
                throw new IllegalArgumentException(
                    "Refund xảy ra trước giao dịch gốc"
                );
            }

            long refunded = before.refundedByTransfer()
                .getOrDefault(x.originalTransferId(), 0L);
            long remaining =
                Math.subtractExact(original.amountVnd(), refunded);

            if (x.amountVnd() > remaining) {
                throw new IllegalArgumentException(
                    "Tổng hoàn vượt tiền giao dịch gốc"
                );
            }

            return List.of(
                new JournalEntry(x.id(), x.merchant(), -x.amountVnd()),
                new JournalEntry(x.id(), x.customer(), x.amountVnd())
            );
        }

        // Java 17 không có pattern switch chuẩn cho sealed hierarchy.
        // Nếu thêm subtype, phải cập nhật hàm và các test.
        throw new IllegalStateException(
            "Loại giao dịch chưa hỗ trợ: " + transaction.getClass()
        );
    }

    static ApplyResult apply(
        Ledger before, Transaction transaction
    ) {
        Objects.requireNonNull(before, "before");
        Objects.requireNonNull(transaction, "transaction");

        Transaction previous =
            before.processed().get(transaction.id());

        if (previous != null) {
            if (!previous.equals(transaction)) {
                throw new IllegalArgumentException(
                    "TxId đã dùng cho payload khác"
                );
            }
            return new ApplyResult(before, List.of(), false);
        }

        // Mọi thay đổi chỉ ghi vào Map cục bộ mới.
        List<JournalEntry> entries = entriesFor(before, transaction);
        Map<AccountId, Long> nextBalances =
            new HashMap<>(before.balances());

        for (JournalEntry entry : entries) {
            Long oldBalance = nextBalances.get(entry.account());

            if (oldBalance == null) {
                throw new IllegalArgumentException(
                    "Tài khoản chưa đăng ký: " + entry.account()
                );
            }

            long newBalance =
                Math.addExact(oldBalance, entry.deltaVnd());
            if (newBalance < 0L) {
                throw new IllegalArgumentException(
                    "Không đủ tiền để áp dụng giao dịch"
                );
            }

            nextBalances.put(entry.account(), newBalance);
        }

        Map<TxId, Transaction> nextProcessed =
            new HashMap<>(before.processed());
        nextProcessed.put(transaction.id(), transaction);

        Map<TxId, Long> nextRefunded =
            new HashMap<>(before.refundedByTransfer());

        if (transaction instanceof Refund refund) {
            long already = nextRefunded.getOrDefault(
                refund.originalTransferId(), 0L
            );
            nextRefunded.put(
                refund.originalTransferId(),
                Math.addExact(already, refund.amountVnd())
            );
        }

        // Chỉ khi tất cả điều kiện đã PASS mới công bố Ledger mới.
        Ledger after =
            new Ledger(nextBalances, nextProcessed, nextRefunded);
        return new ApplyResult(after, entries, true);
    }

    // Fold thuần trên một batch; không tự commit DB.
    static Ledger applyAll(
        Ledger initial,
        List<? extends Transaction> transactions
    ) {
        Ledger cursor = Objects.requireNonNull(initial, "initial");

        for (Transaction tx : transactions) {
            cursor = apply(cursor, tx).ledger();
        }
        return cursor;
    }
}

public class TransactionLab {
    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void equal(long actual, long expected, String label) {
        if (actual != expected) {
            throw new AssertionError(
                label + ": expected " + expected + ", got " + actual
            );
        }
    }

    static void mustFail(Runnable action, String label) {
        try {
            action.run();
        } catch (IllegalArgumentException | ArithmeticException expected) {
            return;
        }
        throw new AssertionError("Đáng ra phải từ chối: " + label);
    }

    static long systemTotal(Ledger ledger) {
        long sum = 0L;
        for (long balance : ledger.balances().values()) {
            sum = Math.addExact(sum, balance);
        }
        return sum;
    }

    public static void main(String[] args) {
        AccountId alice = new AccountId("alice");
        AccountId merchant = new AccountId("merchant");
        AccountId bob = new AccountId("bob");

        Ledger initial = Ledger.empty(alice, merchant, bob);
        Instant at = Instant.parse("2026-01-01T00:00:00Z");

        TopUp topUp = new TopUp(
            new TxId("TX-001"), alice, 300_000L, at
        );
        Transfer payment = new Transfer(
            new TxId("TX-002"), alice, merchant,
            120_000L, at.plusSeconds(10)
        );
        Refund partialRefund = new Refund(
            new TxId("TX-003"), payment.id(), merchant, alice,
            30_000L, at.plusSeconds(20)
        );
        Transfer sendToBob = new Transfer(
            new TxId("TX-004"), alice, bob,
            50_000L, at.plusSeconds(30)
        );
        CashOut cashOut = new CashOut(
            new TxId("TX-005"), bob,
            10_000L, at.plusSeconds(40)
        );

        List<Transaction> batch = List.of(
            topUp, payment, partialRefund, sendToBob, cashOut
        );
        Ledger after = Engine.applyAll(initial, batch);

        // Oracle tính tay theo bảng ở mục 1.
        equal(initial.balances().get(alice), 0L, "Snapshot ban đầu");
        equal(after.balances().get(alice), 160_000L, "alice");
        equal(after.balances().get(merchant), 90_000L, "merchant");
        equal(after.balances().get(bob), 40_000L, "bob");
        equal(systemTotal(after), 290_000L, "Tổng hệ ví");
        equal(after.processed().size(), 5L, "Số TxId đã áp dụng");
        equal(
            after.refundedByTransfer().get(payment.id()),
            30_000L, "Tổng hoàn của TX-002"
        );

        // Cùng ID và cùng payload: xử lý lại không nhân đôi.
        ApplyResult duplicate = Engine.apply(after, partialRefund);
        check(!duplicate.applied(), "Replay phải là no-op");
        check(duplicate.ledger() == after, "Dùng lại snapshot cũ");
        check(duplicate.journal().isEmpty(), "Replay không có journal");

        // Dùng biến final để lambda không capture biến bị gán lại.
        Ledger fixed = after;

        mustFail(
            () -> Engine.apply(
                fixed,
                new Refund(
                    new TxId("TX-006"), payment.id(),
                    merchant, alice, 90_001L, at.plusSeconds(50)
                )
            ),
            "Hoàn vượt số dư giới hạn 90000"
        );

        mustFail(
            () -> Engine.apply(
                fixed,
                new CashOut(
                    new TxId("TX-007"), bob,
                    50_000L, at.plusSeconds(60)
                )
            ),
            "Rút vượt số dư 40000"
        );

        mustFail(
            () -> Engine.apply(
                fixed,
                new TopUp(
                    partialRefund.id(), bob,
                    1L, at.plusSeconds(70)
                )
            ),
            "Dùng lại TxId với payload khác"
        );

        mustFail(
            () -> new Transfer(
                new TxId("BAD-1"), alice, alice, 1L, at
            ),
            "Chuyển giữa cùng tài khoản"
        );

        mustFail(
            () -> new TopUp(
                new TxId("BAD-2"), alice, 0L, at
            ),
            "Amount không dương"
        );

        mustFail(
            () -> Engine.apply(
                fixed,
                new TopUp(
                    new TxId("BAD-3"), alice, Long.MAX_VALUE,
                    at.plusSeconds(80)
                )
            ),
            "Tràn long khi cộng số dư"
        );

        check(
            fixed.processed().size() == 5,
            "Giao dịch lỗi không được sửa snapshot"
        );

        System.out.println(
            "ALICE=" + fixed.balances().get(alice)
        );
        System.out.println(
            "MERCHANT=" + fixed.balances().get(merchant)
        );
        System.out.println(
            "BOB=" + fixed.balances().get(bob)
        );
        System.out.println("TOTAL=" + systemTotal(fixed));
        System.out.println("PROCESSED=" + fixed.processed().size());
        System.out.println(
            "REFUNDED_FOR_TX-002="
            + fixed.refundedByTransfer().get(payment.id())
        );
        System.out.println(
            "DUPLICATE_APPLIED=" + duplicate.applied()
        );
        System.out.println("PASS");
    }
}
~~~

### Kết quả dự kiến

~~~text
ALICE=160000
MERCHANT=90000
BOB=40000
TOTAL=290000
PROCESSED=5
REFUNDED_FOR_TX-002=30000
DUPLICATE_APPLIED=false
PASS
~~~

Nếu không ra kết quả này, **không chỉnh oracle để khớp code**. Hãy kiểm tra hướng debit/credit, số tiền, giới hạn refund, replay và lỗi vượt số dư. Mã minh họa chưa được chạy trong lượt soạn bài; kết quả trên được suy ra từ hợp đồng và phép tính tay.

## 5. Phân tích các lớp dữ liệu

### 5.1. Value types cho định danh

`TxId` và `AccountId` đều chứa `String`, nhưng là **hai kiểu Java khác nhau**. Không thể vô ý truyền `TxId` vào nơi yêu cầu `AccountId` mà vẫn biên dịch đúng. Mỗi record xác minh giá trị không null, không blank và không có khoảng trắng bao ngoài theo quy tắc lab. Đây là một chính sách định danh **có chủ ý**, không đồng nghĩa mọi ứng dụng phải tự trim ID hoặc tự cho phép Unicode/chuỗi bất kỳ.

Sử dụng wrapper type giúp hạn chế **primitive obsession**: nhiều chuỗi giống nhau về cú pháp nhưng khác ý nghĩa và khác quyền sử dụng.

### 5.2. Sealed interface biểu diễn tổng các biến thể

~~~java
sealed interface Transaction
    permits TopUp, CashOut, Transfer, Refund {
    TxId id();
    long amountVnd();
    Instant occurredAt();
}
~~~

Ở đây:

- Mỗi subtype `record` phải cung cấp các accessor theo tên component phù hợp với interface.
- Java kiểm tra các subtype được phép theo ràng buộc `permits`.
- Không thể dùng `new Transaction(...)` vì interface không có constructor.
- `Refund` có `originalTransferId`; `TopUp` không có trường thừa này.
- Trạng thái không hợp lệ về **hình dạng type** được loại bỏ ngay khi thiết kế.
- Các quy tắc phụ thuộc **lịch sử** (giao dịch gốc có tồn tại, đã hoàn bao nhiêu) vẫn nằm trong `Engine`.

**Không nên thay sealed interface bằng `enum TransactionType` cộng một record chứa hàng chục nullable field** chỉ để tránh tạo bốn kiểu. Enum có thể hữu ích làm tag trên wire, nhưng không tự bảo vệ hình dạng payload của mỗi biến thể trong bộ nhớ.

### 5.3. Compact canonical constructors và bất biến

Trong một record:

~~~java
record CashOut(
    TxId id, AccountId account,
    long amountVnd, Instant occurredAt
) implements Transaction {
    public CashOut {
        Checks.base(id, amountVnd, occurredAt);
        Objects.requireNonNull(account);
    }
}
~~~

Mặc dù record có các component field `private final`, **Java không tự kiểm tra** amount dương hay ID không null. Compact constructor là nơi rõ ràng để kiểm tra contract từng loại. Khi khối constructor hoàn tất bình thường, các parameter đã kiểm tra được gán vào component field tương ứng.

Các component hiện dùng `String`, `Instant`, primitive hoặc value record, nên không có `List`/array mutable lọt vào graph. Nếu thêm `List<Line>` hoặc `byte[] metadata`, phải **defensive copy** đúng ranh giới; `record` không tự bất biến sâu.

### 5.4. Long VND và arithmetic chính xác

Trong lab, `long amountVnd` là **số nguyên đơn vị VND**, không phải `double` số tiền. Các constructor yêu cầu `amountVnd > 0`; `Math.addExact` và `Math.subtractExact` phát hiện overflow bằng `ArithmeticException`.

Ví dụ `Math.addExact(160_000L, Long.MAX_VALUE)` bị từ chối; nếu dùng `a + b` bình thường, kết quả có thể tràn sang âm mà không báo lỗi. Tuy nhiên `long` chỉ chứa đến `9.223.372.036.854.775.807`, nên tiền thật với nhiều đơn vị/định giá có thể cần `BigDecimal` hoặc minor-units type với giới hạn khác. **Không** đổi số lớn về JavaScript `number` nếu vượt miền nguyên an toàn khi gửi API.

### 5.5. JournalEntry không phải giao dịch mới

`JournalEntry` là **kết quả được suy ra** khi áp dụng một giao dịch. Ví dụ Transfer 120.000 tạo hai entry:

~~~text
TX-002: alice    -120000
TX-002: merchant +120000
-------------------------
Tổng delta nội bộ: 0
~~~

TopUp và CashOut mỗi loại có một entry ở ví nội bộ và một phía **đối ứng bên ngoài chưa được mô hình hóa** trong bài. Nếu xây kế toán chính thức, phải đưa các tài khoản đối ứng, loại tài sản, nợ phải trả và quy tắc sổ kép vào thiết kế — không gọi journal tối giản này là một hệ double-entry hoàn chỉnh.

### 5.6. Record Ledger và nguồn sự thật của trạng thái

`Ledger` chứa ba map:

| Field | Ý nghĩa | Giá trị bất biến? |
| --- | --- | --- |
| `balances: Map<AccountId, Long>` | Số dư ví | Key `AccountId` value type, value `Long`; map copy |
| `processed: Map<TxId, Transaction>` | ID→giao dịch đã áp dụng | Key và bốn subtype record value; map copy |
| `refundedByTransfer: Map<TxId, Long>` | Tổng hoàn cho transfer gốc | Key/value bất biến, map copy |

`Map.copyOf` bảo vệ cấu trúc Map đã lưu, không tự tạo deep copy các object bên trong. **Trong bài này** graph an toàn vì cả key và value đã là kiểu bất biến (bao gồm transaction records có component bất biến). Nếu sau này thêm một `byte[]` hay `ArrayList` vào Transaction, phải đánh giá lại kết luận.

Constructor `Ledger` cũng xác minh số dư không âm, khóa `processed` đúng ID transaction, và tổng hoàn đã lưu không vượt transfer gốc. Đây là ràng buộc **cục bộ của snapshot**. Các quy tắc chuyển trạng thái, như “tài khoản có đủ tiền không” và “refund đảo đúng giao dịch nào”, được kiểm tra khi xử lý command.

## 6. Biểu diễn quy trình như phép biến đổi dữ liệu

~~~mermaid
flowchart TD
    A["Transaction subtype hợp lệ"] --> B["Kiểm tra TxId đã processed?"]
    C["Ledger snapshot trước"] --> B
    B -->|"Trùng ID + giống payload"| D["Trả no-op, giữ Ledger trước"]
    B -->|"Trùng ID + khác payload"| E["Từ chối conflict"]
    B -->|"ID mới"| F["Kiểm tra quan hệ và refund cap"]
    F --> G["Sinh JournalEntry theo loại"]
    G --> H["Copy Map balances và áp dụng delta"]
    H --> I{"Đủ tiền, không overflow?"}
    I -->|"Không"| J["Từ chối, không sửa snapshot trước"]
    I -->|"Có"| K["Copy processed/refund Map, tạo Ledger mới"]
    K --> L["Trả ApplyResult"]
~~~

Bước quan trọng là `Engine.apply` **không đụng Map bên trong `Ledger before`**. Nó sao chép sang những Map cục bộ, áp dụng delta và chỉ tạo `new Ledger(...)` sau khi mọi điều kiện vượt qua.

Nếu một giao dịch Transfer có đủ tiền bên gửi nhưng bên nhận sẽ tràn `long`, phép cộng bên nhận ném lỗi. Map cục bộ có thể đã bị thay đổi một phần, nhưng **Map thuộc snapshot đầu vào không bị sửa** và không có kết quả mới được công bố. Đó là tính **all-or-nothing trong phép biến đổi trong RAM**.

**Không đánh đồng điều này với DB transaction.** Nếu một phiên bản production vừa cập nhật database vừa publish event rồi một thao tác thất bại, cần transaction/outbox/idempotency riêng để bảo đảm tính nguyên tử bền vững.

## 7. Kiểm chứng kịch bản trước khi mở rộng

Từ chương trình chính, ta có thể đối chiếu bằng tay:

~~~text
Ban đầu:
  alice = 0; merchant = 0; bob = 0

TopUp +300000:
  alice = 300000

Transfer alice -> merchant 120000:
  alice = 180000; merchant = 120000

Refund TX-002 30000:
  alice = 210000; merchant = 90000
  refundedByTransfer[TX-002] = 30000

Transfer alice -> bob 50000:
  alice = 160000; bob = 50000

CashOut bob 10000:
  bob = 40000

Kết:
  alice 160000 + merchant 90000 + bob 40000 = 290000.
~~~

Các kiểm tra chủ chốt:

1. Snapshot `initial` vẫn có ba số dư 0 sau khi đã áp dụng batch.
2. `after.processed().size() == 5`.
3. Tổng hoàn `TX-002` đúng 30.000, còn tối đa 90.000.
4. Replay nguyên payload `TX-003` trả `applied=false`, journal rỗng, không đổi snapshot.
5. Gửi cùng `TxId` nhưng loại/payload khác ném lỗi.
6. Rút tiền vượt số dư bị từ chối.
7. Hoàn tiền vượt phần chưa hoàn bị từ chối.
8. Chuyển giữa cùng tài khoản hoặc amount 0 bị từ chối tại constructor.
9. Cộng số tiền tràn `long` bị từ chối.
10. Các giao dịch bị từ chối không được thêm vào `processed`.

Đây là **test nghiệp vụ**, không phải đánh giá tốc độ; thứ tự ưu tiên là đúng dữ liệu trước khi tối ưu.

## 8. Bài tập có hướng dẫn: hoàn tiền nhiều lần

**Nhiệm vụ:** sửa `main` để thêm một giao dịch hoàn tiền `TX-008` trị giá **90.000 VND** sau khi năm giao dịch chính đã xử lý. Đó là số tiền còn có thể hoàn cho `TX-002`.

### Bước A — Tính kết quả trước khi code

Trước khi hoàn lần thứ hai:

~~~text
alice    = 160000
merchant =  90000
bob      =  40000
refunded[TX-002] = 30000
~~~

Sau khi hoàn tiếp 90.000:

~~~text
alice    = 250000
merchant =      0
bob      =  40000
refunded[TX-002] = 120000
Tổng ba ví vẫn = 290000
~~~

Việc hoàn không làm tạo tiền mới: merchant giảm 90.000 và Alice tăng 90.000.

### Bước B — Thêm vào `main` sau biến `fixed`

~~~java
Refund finalRefund = new Refund(
    new TxId("TX-008"), payment.id(),
    merchant, alice, 90_000L, at.plusSeconds(90)
);

ApplyResult fullRefund = Engine.apply(fixed, finalRefund);
Ledger fullyRefunded = fullRefund.ledger();

equal(fullyRefunded.balances().get(alice), 250_000L, "Alice");
equal(fullyRefunded.balances().get(merchant), 0L, "Merchant");
equal(fullyRefunded.balances().get(bob), 40_000L, "Bob");
equal(systemTotal(fullyRefunded), 290_000L, "Bảo toàn tổng");
equal(
    fullyRefunded.refundedByTransfer().get(payment.id()),
    120_000L,
    "Tổng hoàn chạm giới hạn"
);

// Snapshot fixed trước đó không được bị sửa.
equal(fixed.balances().get(alice), 160_000L, "Snapshot cũ");
~~~

### Bước C — Thử hoàn vượt giới hạn

Sau khi hoàn đủ 120.000, một refund dù chỉ **1 VND** nữa phải bị từ chối.

~~~java
mustFail(
    () -> Engine.apply(
        fullyRefunded,
        new Refund(
            new TxId("TX-009"), payment.id(),
            merchant, alice, 1L, at.plusSeconds(100)
        )
    ),
    "Không được hoàn vượt transfer gốc"
);
~~~

**Giải thích:** `Refund` là một **loại dữ liệu**, còn giới hạn hoàn là **bất biến phụ thuộc trạng thái**. Constructor của `Refund` không thể biết các giao dịch hoàn trước đó; `Engine.apply` phải tra `refundedByTransfer`.

### Bước D — Kiểm tra đúng tài khoản

Nếu gửi refund với `merchant=bob` và `customer=alice` thay vì người nhận thực tế của transfer gốc, `Engine.entriesFor` phải từ chối ngay cả khi Bob đang có đủ tiền. Nếu không, một TxId gốc có thể bị lợi dụng để chuyển tiền từ tài khoản sai.

~~~java
mustFail(
    () -> Engine.apply(
        fixed,
        new Refund(
            new TxId("BAD-REFUND"), payment.id(),
            bob, alice, 1L, at.plusSeconds(110)
        )
    ),
    "Refund phải đảo đúng người nhận/người gửi"
);
~~~

**Vẫn còn vấn đề production:** xác minh vai trò merchant/customer và quyền tạo refund **không** được chỉ dựa vào tên field hay client tự khai báo. Server phải kiểm tra authorization và liên kết giao dịch gốc với chính sách chủ tài khoản.

## 9. Bài tập có hướng dẫn: phân biệt replay, conflict và double spending

Một message broker có thể giao lại cùng message. Nếu client gửi lại lệnh sau khi timeout, server cũng có thể nhận yêu cầu nhiều lần. Hai tình huống cần tách:

| Tình huống | Quy tắc trong lab |
| --- | --- |
| `TxId` chưa xử lý | Kiểm tra và áp dụng một lần |
| `TxId` đã xử lý, toàn bộ payload giống hệt | Trả no-op, không tạo journal |
| `TxId` đã xử lý, payload khác | Từ chối: ID bị tái sử dụng không hợp lệ |
| Giao dịch có ID **mới** nhưng tình cờ nội dung kinh tế giống giao dịch cũ | Được xem là giao dịch khác theo hợp đồng hiện tại |
| Hai yêu cầu cạnh tranh trên cùng số dư | Bản chạy thuần không có race; storage production cần atomic commit/CAS |

### Tại sao phải so payload cùng ID?

Nếu server chỉ kiểm tra `processed.containsKey(tx.id())` rồi bỏ qua mọi thứ, một ID bị dùng lại với payload khác có thể che sự cố client hoặc một hành vi không hợp lệ. Trong lab, `Transaction` luôn là record với các component bất biến; generated `equals` so theo **loại record và component** nên có thể phân biệt `Refund` và `CashOut` cùng ID.

Tuy nhiên, có hai điểm thực tế:

1. Nếu một subtype chứa `byte[]`, record-generated equality với mảng là **reference identity**, không phải content equality; nếu dùng mảng payload, cần một cách canonical/value equality phù hợp.
2. Nếu client coi thời gian xử lý là metadata linh hoạt, việc gửi lại cùng business intent nhưng `occurredAt` khác sẽ thành **payload khác**. Phải quyết định phần nào được canonicalize và **khóa idempotency** đại diện cho ý định nghiệp vụ gì, thay vì tùy tiện bỏ bớt trường khi so.

### Vì sao phép biến đổi thuần chưa ngăn race ở server?

Giả sử hai worker cùng đọc snapshot Bob có 40.000 VND và đồng thời nhận hai CashOut khác ID, mỗi lệnh rút 30.000. Cả hai có thể độc lập tính ra số dư 10.000. Nếu cùng ghi đè vào database mà không kiểm soát cạnh tranh, hệ thống có thể **chấp nhận hai lệnh rút** nhưng số dư ghi lại chỉ trừ một lần.

Ở quy mô production, cần:

- Giao dịch DB với khóa/isolation phù hợp; hoặc
- Optimistic concurrency bằng `revision` và câu lệnh cập nhật có điều kiện (*compare-and-swap*); hoặc
- Một owner/actor xử lý tuần tự các thay đổi của cùng account, có lưu bền và recovery phù hợp.

**`record` bất biến không tự bảo đảm serialization của nhiều writer.** Nó giúp logic xử lý từng snapshot dễ suy luận; việc chọn snapshot **nào được commit** là nhiệm vụ của lớp lưu trữ/điều phối.

## 10. Cẩn trọng với mức “an toàn” mà record thật sự mang lại

### 10.1. Bất biến sâu dựa trên toàn bộ graph

Trong chương trình:

~~~text
Ledger
  ├── Map<AccountId, Long>
  ├── Map<TxId, Transaction>
  │     ├── TopUp / CashOut / Transfer / Refund
  │     └── các component: typed IDs, Instant, long
  └── Map<TxId, Long>
~~~

`Map.copyOf` bảo vệ các Map và những key/value trong bài là những value object không có setter hoặc mảng mutable. Vì vậy snapshot `Ledger` được dùng **theo cách chuẩn trong Engine** có tính bất biến sâu thực dụng.

Nhưng cần nêu rõ giới hạn: record `Ledger` có **canonical constructor có thể được gọi từ code khác trong cùng phạm vi truy cập**. Constructor đang kiểm tra ba Map, số dư và giới hạn refund đã lưu, nhưng **không replay toàn bộ lịch sử** để bảo đảm mỗi `Refund` trong `processed` được phản ánh chính xác ở `refundedByTransfer`, mọi account có tồn tại hay tổng các thay đổi khớp số dư mở đầu. Đừng nhận trực tiếp các Map này từ nguồn không tin cậy rồi cho rằng một `new Ledger(...)` đã có bằng chứng lịch sử đầy đủ. Trong sản phẩm thật, nên giới hạn quyền tạo state, dùng factory/reducer được kiểm soát, hoặc đối soát/replay từ event log đã xác thực.

### 10.2. Map.copyOf và List.copyOf không deep freeze mọi thứ

~~~java
// Ví dụ phản diện: record có List mutable vẫn có thể đổi từ bên ngoài.
record UnsafeBatch(List<Transaction> transactions) { }

// Bảo vệ cấp List với các Transaction value records của lab.
record TransactionBatch(List<Transaction> transactions) {
    public TransactionBatch {
        transactions = List.copyOf(
            Objects.requireNonNull(transactions, "transactions")
        );
    }
}
~~~

Ở đây `List.copyOf` là đủ để ngăn mutation cấu trúc của batch **vì phần tử transaction đều bất biến theo graph hiện tại**. Nếu sau này thêm subtype có component `Map<String,Object>` chứa object mutable, nhận định đó có thể không còn đúng.

### 10.3. Null và unknown status

Bốn constructor xử lý null của những component bắt buộc. Tuy nhiên, việc deserialization từ JSON không tự gọi đúng constructor nếu framework có cấu hình riêng hoặc nhận payload lạ. Kiểm thử biên phải bao phủ:

- `null`, trường thiếu, chuỗi rỗng và ID sai;
- `amountVnd=0`, số âm, vượt miền `long`;
- `schemaVersion` không được hỗ trợ;
- `kind` không thuộc bốn loại;
- Loại đúng nhưng field không khớp (ví dụ TopUp có `from`/`to`);
- Giao dịch gốc sai loại, không tồn tại hoặc không thuộc chủ thể;
- Retry cùng ID và payload xung đột;
- Event đến không theo thứ tự nghiệp vụ.

**Sealed hierarchy giới hạn những object Transaction hợp lệ trong JVM, không tự xác thực byte từ mạng.**

## 11. Phân tích lớp reducer: vì sao không viết setter theo từng subtype?

Một cách dễ tạo race:

~~~java
// Phản diện: trạng thái mutable bị sửa dở từng bước.
void unsafeTransfer(
    Map<AccountId, Long> balances,
    AccountId from,
    AccountId to,
    long amount
) {
    balances.put(from, balances.get(from) - amount);
    balances.put(to, balances.get(to) + amount);
    // Nếu giữa hai dòng có exception hoặc reader nhìn vào,
    // số dư có thể ở trạng thái trung gian không hợp lệ.
}
~~~

Code này còn thiếu validate tài khoản, amount, overflow và tình trạng concurrent readers.

Reducer của lab không gọi `put` lên `before.balances()`. Nó tính trên `new HashMap<>(...)`, kiểm tra từng biến đổi, sau đó tạo `Ledger` mới. Một lỗi ở giữa không công bố state mới và không sửa Map đã tồn tại.

**Tuy vậy:** với mỗi giao dịch, `Engine.apply` đang sao chép **toàn bộ** ba Map. Khi số tài khoản/giao dịch tăng tới hàng triệu, đây là lựa chọn minh họa **rõ nghĩa hơn là tối ưu hiệu năng**. Trong hệ thật có thể dùng:

- Persistent map có structural sharing;
- Event-sourced state với materialized projection;
- Một actor sở hữu vùng state mutable nhưng phát snapshot bất biến;
- DB transaction với các row update có điều kiện;
- Phân vùng account theo khóa cùng quy tắc xử lý giao dịch liên vùng.

Mỗi phương án giữ cùng **hợp đồng nghiệp vụ**, nhưng có chi phí RAM/GC/I/O/concurrency khác. Không tối ưu performance bằng cách để caller tự sửa `Ledger.balances`.

## 12. Kiểm thử tính đúng bằng properties

Bộ dữ liệu cố định cho ta oracle rõ ràng, nhưng không bao phủ mọi tổ hợp. Có thể xây thêm **property-based tests** hoặc test tạo input bằng seed cố định.

### Những tính chất cần luôn đúng

| Property | Điều kiện áp dụng |
| --- | --- |
| Mọi số dư `>= 0` | Với mọi `Ledger` được tạo hợp lệ |
| TxId không được xử lý hai lần có hiệu ứng | Khi retry **cùng payload** |
| Transfer không đổi tổng ba ví | Nếu ứng dụng thành công và tất cả account nằm trong ledger |
| Refund không đổi tổng ba ví | Tương tự, đồng thời refund phải hợp lệ |
| TopUp làm tổng tăng đúng amount | Với account hợp lệ, không overflow |
| CashOut làm tổng giảm đúng amount | Với account đủ tiền |
| Tổng hoàn theo transfer không vượt số tiền gốc | Sau mọi transaction đã áp dụng |
| Khi apply lỗi, snapshot trước không đổi | Vì không mutation đầu vào |
| Các journal entry dùng đúng TxId | Với một lần áp dụng thành công |
| Tổng delta journal khớp thay đổi tổng số dư | Với tất cả các entry có cùng phạm vi tài khoản |
| Replay không phát journal mới | Với ID và payload đã xử lý |

### Helper kiểm tra journal có thể thêm vào TransactionLab

~~~java
static long journalDelta(List<JournalEntry> entries) {
    long total = 0L;
    for (JournalEntry e : entries) {
        total = Math.addExact(total, e.deltaVnd());
    }
    return total;
}

static long externalDelta(Transaction tx) {
    if (tx instanceof TopUp x) {
        return x.amountVnd();
    }
    if (tx instanceof CashOut x) {
        return -x.amountVnd();
    }
    if (tx instanceof Transfer || tx instanceof Refund) {
        return 0L;
    }
    throw new IllegalStateException("Chưa hỗ trợ subtype");
}

static void checkOneStep(
    Ledger before,
    Transaction tx,
    ApplyResult result
) {
    if (!result.applied()) {
        check(result.ledger() == before, "No-op phải giữ snapshot");
        check(result.journal().isEmpty(), "No-op phải rỗng");
        return;
    }
    equal(
        journalDelta(result.journal()),
        externalDelta(tx),
        "Delta journal"
    );
    equal(
        Math.subtractExact(
            systemTotal(result.ledger()), systemTotal(before)
        ),
        externalDelta(tx),
        "Delta toàn hệ"
    );
    for (long balance : result.ledger().balances().values()) {
        check(balance >= 0L, "Không có số dư âm");
    }
}
~~~

**Cách tích hợp:** gọi `checkOneStep(state, tx, result)` cho từng transaction **trước khi chuyển `state = result.ledger()`**. Với một test random, lưu seed để có thể tái lập; sinh các giao dịch hợp lệ theo đúng lịch sử hoặc chủ ý tạo giao dịch lỗi để kiểm tra bị từ chối.

Các property trên dựa vào **hợp đồng ví tối giản**. Chúng không thay thế việc test authorization, đối soát ngân hàng, rounding/fees hoặc hệ thống nhiều tiền tệ.

### Test các đường thất bại

Một transaction bị từ chối không chỉ vì amount âm. Hãy tạo bảng tình huống:

| Input | Đường từ chối cần có |
| --- | --- |
| `new TopUp(null, alice, 1, at)` | ID bắt buộc |
| `new CashOut(id, bob, 0, at)` | Amount không dương |
| `new Transfer(id, alice, alice, 100, at)` | Hai tài khoản trùng |
| `new Transfer(id, alice, unknown, 100, at)` | Tài khoản chưa đăng ký |
| `new Refund(id, unknownTxId, merchant, alice, 1, at)` | Giao dịch gốc không tồn tại |
| Refund trỏ tới một TopUp | Giao dịch gốc sai loại |
| Refund đảo sai from/to | Không khớp chiều chuyển tiền gốc |
| Refund xảy ra trước timestamp gốc | Không thỏa quy tắc thời gian của lab |
| Hoàn nhiều lần vượt tổng gốc | Không thỏa refund cap |
| CashOut vượt balance | Không đủ tiền |
| TopUp làm balance > `Long.MAX_VALUE` | ArithmeticException |
| TxId trùng với payload khác | Xung đột idempotency |
| Cùng payload và TxId được gửi lại | `applied=false`, không tạo journal |

**Đừng thay một expected exception bằng `catch(Exception)` bao tất cả** mà không phân loại: NullPointerException do bug, lỗi invariant dự kiến và lỗi hạ tầng cần được phân biệt trong code thực.

## 13. Dữ liệu nhiều phiên bản, JSON và ranh giới tin cậy

Trong hệ thống API, dữ liệu wire có thể mang tag và schema version:

~~~json
{
  "schemaVersion": 1,
  "kind": "transfer",
  "id": "TX-002",
  "from": "alice",
  "to": "merchant",
  "amountVnd": "120000",
  "occurredAt": "2026-01-01T00:00:10Z"
}
~~~

**Đây không phải Java Transaction object.** Nó là dữ liệu từ bên ngoài, cần:

1. Kiểm tra kích cỡ byte, UTF-8/JSON hợp lệ và số trường.
2. Kiểm tra `schemaVersion` được hỗ trợ.
3. Kiểm tra `kind` thuộc allowlist.
4. Với từng kind, kiểm tra **đúng các field cần thiết** và kiểu của chúng; không dựa vào `(Transfer) jsonValue`.
5. Parse tiền từ **chuỗi số nguyên thập phân** sang `long` một cách có kiểm soát.
6. Parse timestamp bằng `Instant.parse` và quyết định quy tắc múi giờ.
7. Tạo subtype `record` qua constructor validate.
8. Kiểm tra authorization và quan hệ giao dịch với trạng thái hệ thống **sau khi** có domain command hợp lệ.

### Ví dụ bộ parser cho riêng loại TopUp

Đoạn này minh họa một biên cụ thể, **không phải decoder đầy đủ cho cả bốn loại**:

~~~java
import java.time.Instant;
import java.util.Map;
import java.util.Set;

final class TopUpWireParser {
    private TopUpWireParser() { }

    static String requiredString(
        Map<String, Object> data, String field
    ) {
        Object value = data.get(field);
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException(
                "Trường không phải chuỗi: " + field
            );
        }
        return text;
    }

    static long parsePositiveVnd(String text) {
        if (!text.matches("[1-9][0-9]*")) {
            throw new IllegalArgumentException(
                "Số tiền phải là chuỗi số nguyên dương"
            );
        }
        return Long.parseLong(text); // Báo lỗi khi tràn long.
    }

    static TopUp parse(Map<String, Object> wire) {
        Set<String> allowed = Set.of(
            "schemaVersion", "kind", "id",
            "account", "amountVnd", "occurredAt"
        );
        if (!wire.keySet().equals(allowed)) {
            throw new IllegalArgumentException(
                "Thiếu hoặc thừa field TopUp"
            );
        }
        if (!Integer.valueOf(1).equals(wire.get("schemaVersion"))
                || !"top_up".equals(wire.get("kind"))) {
            throw new IllegalArgumentException(
                "Version/kind không hỗ trợ"
            );
        }

        return new TopUp(
            new TxId(requiredString(wire, "id")),
            new AccountId(requiredString(wire, "account")),
            parsePositiveVnd(requiredString(wire, "amountVnd")),
            Instant.parse(requiredString(wire, "occurredAt"))
        );
    }
}
~~~

Parser TopUp này nhận `Map<String,Object>` đã được một JSON library decode và có **đúng kiểu Java dự kiến**; thư viện có thể ánh xạ số JSON thành `Integer`, `Long` hoặc `BigDecimal` tùy cấu hình. Hợp đồng wire nên đặt `schemaVersion` là integer và tiền là **string**. Khi production cần cho phép một số field tùy chọn, thay điều kiện key-set chính xác bằng kiểm tra **required/optional allowlist** có phân biệt absent, null và default.

Với `Transfer`/`Refund`, hãy viết parser riêng theo kind, không tạo một record tổng hợp đầy null field rồi cast tùy ý. Đừng tự chuyển `"true"` thành boolean hay `"120000.9"` thành 120000 để cho qua lỗi. Sealed type chỉ mạnh sau khi biên không tin cậy đã được validate.

### Thêm một subtype là thay đổi hợp đồng

Khi thêm `ServiceFee` hoặc `Chargeback`:

- Cập nhật `permits` trong `Transaction` và tạo subtype record.
- Cập nhật `entriesFor` và `externalDelta`.
- Cập nhật JSON kind/serializer và ma trận reader–writer.
- Thêm fixture và test cho code cũ nhận loại mới.
- Quy định cách version cũ xử lý subtype chưa biết: từ chối có kiểm soát hoặc có gateway chuyển đổi thật sự tương thích.

Ở Java 17, chuỗi `if (transaction instanceof ... )` trong lab **không được compiler kiểm tra đầy đủ theo sealed subtype như một exhaustive pattern switch chuẩn**. Vì vậy nhánh cuối ném lỗi là một *fail-closed safeguard*, còn **test và code review phải phát hiện** subtype mới chưa được xử lý. Pattern switch trên sealed types được hỗ trợ ổn định ở các Java mới hơn, nhưng không nên âm thầm dùng cú pháp yêu cầu preview trong một lab Java 17.

## 14. Lưu bền, outbox và phục hồi sau crash

`Ledger` trong mã chỉ ở RAM. Nếu process chết sau khi trả `PASS`, toàn bộ Map biến mất trừ khi hệ thống có lưu trữ. Để triển khai dịch vụ thật, cần định nghĩa **nguồn sự thật** và transaction boundary.

Một kiến trúc minh họa:

~~~mermaid
flowchart LR
    A["HTTP / message command"] --> B["Validate wire + authorization"]
    B --> C["Nạp snapshot, revision"]
    C --> D["Engine.apply thuần"]
    D --> E["DB transaction: CAS balances/revision"]
    E --> F["Ghi processed ID + journal/outbox"]
    F --> G["Commit"]
    G --> H["Outbox publisher"]
    H --> I["Consumers / projections"]
~~~

**Bất biến quan trọng:** kiểm tra idempotency, cập nhật số dư và ghi journal/outbox phải được bảo vệ bởi **cùng transaction hoặc cơ chế tương đương**, không chỉ xử lý nối tiếp trong một thread rồi hy vọng mạng/DB không lỗi.

Ví dụ vấn đề crash:

- DB đã cập nhật số dư nhưng process chết trước khi lưu `TxId` đã xử lý → retry có thể trừ tiền lần nữa.
- Đã gửi event nhưng transaction DB rollback → consumer thấy một giao dịch chưa thực sự commit.
- Outbox publisher có thể gửi cùng event hai lần sau crash → consumer cần idempotency.
- Hai writer có thể cùng đọc revision cũ → cần cập nhật có điều kiện để một giao dịch phải retry hoặc bị từ chối.

Câu lệnh optimistic concurrency minh họa:

~~~sql
UPDATE accounts
SET balance_vnd = :next_balance,
    revision = revision + 1
WHERE account_id = :account_id
  AND revision = :observed_revision;
-- Phải kiểm tra affected_rows = 1.
~~~

**Không dùng riêng câu UPDATE này để thực thi một transfer hai tài khoản.** Transfer cần commit *tất cả thay đổi liên quan* trong một transaction phù hợp, có kiểm tra số dư và version; quy tắc chống deadlock/lock order, idempotency và journal phải được thiết kế đầy đủ.

### Event log và replay

Có thể lưu các transaction đã commit thành event log và tái tạo state bằng `applyAll` trên snapshot mở đầu. Để replay có cùng kết quả:

- Giữ schema version và ý nghĩa tiền/timestamp ổn định.
- Bảo toàn thứ tự nhân quả của các giao dịch ảnh hưởng cùng tài khoản.
- Không dựa vào `Instant.now()` hoặc dữ liệu bên ngoài không được lưu trong event.
- Xác định cách xử lý event trùng, lỗi và snapshot cắt ngang log.
- Đối soát tổng tiền, số dư, refund history và processed IDs.
- Không coi journal memory do demo sinh ra là nguồn sự thật bền nếu chưa được commit.

Đối với dòng sự kiện lớn, map `processed` giữ toàn bộ lịch sử trong RAM sẽ tăng không giới hạn. Production cần chiến lược **lưu bền idempotency keys, retention và replay window** phù hợp với rủi ro giao trùng và thời gian dữ liệu tồn tại; xóa dấu vết quá sớm có thể cho phép replay tạo hiệu ứng lại.

## 15. Batch, AoS/SoA, ECS và SIMD: tối ưu đúng tầng

Trong lab, mỗi giao dịch là một `record`. Danh sách `List<Transaction>` là biểu diễn **theo bản ghi/variant** thuận tiện cho command handling: mỗi subtype có những field hợp lệ của riêng nó. Không cần ép ngay mọi giao dịch vào một bảng cột rộng và đưa `null` vào hàng loạt cột để gọi là DOP.

**Nếu workload chủ yếu tra cứu/tổng hợp hàng triệu giao dịch**, có thể tạo một **read projection chuyên biệt** sau validation:

~~~text
Các transaction đã validate và commit
         ↓ projection có version / watermark
  kindCode[]    : byte[]
  accountIndex[]: int[]
  amountVnd[]   : long[]
  occurredAtMs[]: long[]
         ↓
  Quét theo lô để thống kê số giao dịch / tổng theo loại
~~~

Đây là *Structure of Arrays (SoA)* phục vụ truy vấn, không thay thế sealed hierarchy **ở biên nhập lệnh**. Mỗi index `i` của các cột phải nói về cùng một transaction; `kindCode` phải có ánh xạ schema/version rõ ràng. Với Transfer/Refund có hai account, có thể cần hai cột from/to hoặc **journal rows** dạng account-delta thay vì một account cho mọi loại. Không được ngầm đánh mất phía debit hoặc originalTransferId chỉ để giảm byte.

### Khi nào SoA đáng thử?

- Một hệ phân tích chỉ cần `kind`, `amount` và `occurredAt` cho nhiều phép quét.
- Dữ liệu đã được xác thực, được giữ ổn định theo batch/window.
- Có đủ số phần tử để locality, prefetch, vectorized scans mang lại lợi ích.
- Chi phí tạo/read projection được chia cho nhiều query hoặc hệ xử lý.

### Khi nào không đáng thử?

- API chủ yếu áp dụng một transaction một lần, cần đầy đủ logic trạng thái/refund.
- Chuyển List record sang nhiều cột cho **mỗi** command làm allocation/copy nhiều hơn công việc hữu ích.
- Cần sửa/tra cứu một transaction ngẫu nhiên theo ID, trong khi một Map/index đáp ứng tốt hơn.
- Concurrency khó bảo vệ alignment/snapshot giữa các cột.
- Kiểu tiền không có miền phù hợp với vectorization đang dùng, hoặc phải bảo toàn thứ tự phép tính đặc biệt.

**SIMD không tự tạo ra từ `long[]`.** Nhiều phép tính số đồng nhất có thể vectorize trong điều kiện phù hợp, nhưng logic xử lý transaction có nhánh, lookup, kiểm tra số dư và liên kết lịch sử nên thường cần thuật toán khác trước. **Đo cả conversion, copy, GC, memory bandwidth và end-to-end**, không chỉ một vòng tính trên các cột.

### Gợi ý với ECS

Trong ECS, một system có thể chỉ cần đọc `AccountBalance` và `PendingDelta` theo batch. Nhưng việc **áp dụng giao dịch** nhiều tài khoản có dependency/conflict: hai transfer cùng ghi số dư một tài khoản không thể chạy song song độc lập nếu không có cơ chế đồng bộ/partition đúng. Sealed transaction records phù hợp để biểu diễn **command dữ liệu rõ nghĩa**, còn scheduler ECS phải bảo vệ read/write sets, thứ tự và quyền sở hữu buffer.

## 16. Khi nào phải dùng đúng hợp đồng chứ không “bắt lỗi cho qua”?

Một số anti-pattern rất dễ xuất hiện:

1. **Một record có quá nhiều nullable field** để mô tả bốn loại giao dịch: cho phép tổ hợp sai ngay trong type.
2. **Chuyển amount sang `double`** để tiện JSON: tiền có thể mất độ chính xác.
3. **Dùng phép cộng `+` mà không kiểm tra tràn**: `long` có thể quay vòng âm/dương.
4. **Trừ ví gửi trước khi validate ví nhận** trên state shared mutable: lỗi để lại trạng thái trung gian.
5. **Nhầm `record` với deep immutability** khi thêm List/array mutable mà không defensive copy.
6. **Bỏ qua giao dịch trùng ID mà không so payload**: che xung đột.
7. **Xử lý duplicate message như giao dịch mới**: double charge/double refund.
8. **Không giữ thông tin tổng refund theo transfer gốc**: nhiều partial refund vượt số tiền ban đầu.
9. **Chỉ kiểm tra số dư người mua, không kiểm tra merchant khi hoàn tiền**: số dư âm.
10. **Tin timestamp do client khai báo tuyệt đối** mà không authorization/sự kiện nguồn được xác thực.
11. **Không kiểm tra accountId tồn tại**: tạo “tài khoản ảo” khi cộng Map mặc định 0.
12. **Giả định sealed type thay thế validation JSON**: input ngoài JVM vẫn không đáng tin.
13. **Bổ sung subtype nhưng quên xử lý ở Engine**: nhánh fallback ném lỗi.
14. **Dùng `Map.copyOf` mà chứa value mutable**: snapshot vẫn có thể bị sửa qua alias.
15. **Biến hàm `apply` thành hàm gửi email/ghi DB**: đánh mất tính dễ retry/test của lõi thuần.
16. **Coi in-memory `applyAll` là transaction DB**: crash hoặc nhiều worker có thể làm sai trạng thái bền.
17. **Tối ưu bằng SoA trước khi biết workload**: phức tạp hơn nhưng không giảm thời gian thực.
18. **Đo microbenchmark mà không kiểm tra số dư/journal sau mỗi lần chạy**: nhanh nhưng sai.
19. **Không quan sát tính mới của projection**: dùng read model cũ để cho phép rút vượt số dư.
20. **Khóa idempotency hết hạn quá sớm** so với cửa sổ message có thể replay.

## 17. Checklist tự đánh giá sau khi làm lab

Dùng checklist như tiêu chí kết thúc, không chỉ nhìn dòng `PASS`:

| Hạng mục | Bằng chứng hoàn thành |
| --- | --- |
| Mã chạy theo Java 17 không preview | `javac --release 17` và `java` thành công |
| Đúng bốn subtype | `TopUp`, `CashOut`, `Transfer`, `Refund` triển khai sealed interface |
| Không tạo object sai hình dạng | Constructor validate amount, ID, distinct accounts |
| Không tràn tiền | `Math.addExact`/`subtractExact` và negative tests |
| Số dư đúng | Alice 160.000; merchant 90.000; Bob 40.000 |
| Tổng đúng | 290.000 = 300.000 − 10.000 |
| Refund cap đúng | Đã hoàn 30.000, còn lại 90.000 |
| Replay idempotent | Giao lại `TX-003` trả `applied=false` |
| Conflict được phát hiện | Trùng ID nhưng payload khác ném lỗi |
| Không âm số dư | CashOut/Refund vượt số dư bị từ chối |
| Không mutate snapshot cũ | `initial` và `fixed` không đổi sau apply |
| Journal đúng | Transfer/Refund có delta tổng 0 |
| Defensive copy | Không trả Map mutable từ `Ledger` |
| Biên JSON có chiến lược | Kind/version/schema/amount/authorization rõ |
| Production caveats | Có kế hoạch DB transaction, idempotency bền và outbox |
| Hiệu năng | Không tuyên bố sealed/record tự tăng cache locality |

### Thang đánh giá gợi ý

| Mức | Điều kiện |
| --- | --- |
| **Cơ bản** | Bốn record, Java 17 compile, xử lý đúng 5 giao dịch |
| **Khá** | Đủ negative tests, idempotency, refund cap, snapshot bất biến |
| **Tốt** | Journal properties, batch retry tests và parser wire có validation |
| **Nâng cao** | Đề xuất transaction/CAS, schema evolution, ownership và đo hiệu năng đầy đủ |

Không có điểm thưởng cho việc làm các lớp phức tạp hơn mà **không kiểm soát tính đúng**. Một lời giải dễ đọc, đủ bất biến và có oracle rõ ràng thường phù hợp tinh thần DOP hơn một framework tự chế khó kiểm thử.

## 18. Bài tập tự lực và tình huống chẩn đoán

Các bài sau sử dụng chính mô hình đã triển khai. Với bài cần sửa code, hãy viết **đầu vào, kết quả mong đợi, phép thử sai và phần state được phép thay đổi** trước khi code.

**Bài 1 — Tập biến thể có giới hạn.** Giải thích bằng sơ đồ vì sao `sealed interface Transaction` cùng bốn record an toàn hơn `UnsafeTransaction` có `type` và năm trường nullable. Tạo ba trạng thái vô nghĩa mà mô hình phản diện cho phép.

**Bài 2 — Constructor invariant.** Thử `new TxId(" ")`, `new AccountId("")`, `new Transfer(id, alice, alice, 1, at)`, `new TopUp(id, alice, -1, at)` và timestamp null. Những trường hợp nào phải bị từ chối **trước** khi gọi reducer?

**Bài 3 — Chuyển tiền bảo toàn tổng.** Alice có 100.000 và Bob 40.000, chuyển 60.000. Tính hai số dư sau chuyển và tổng; nêu vì sao tổng delta journal bằng 0.

**Bài 4 — Thiếu tiền.** Alice có 100.000, thử chuyển 100.001. Xác minh exception, Map snapshot cũ và `processed` vẫn không đổi. Vì sao một `Map` cục bộ bị sửa dở không làm hỏng snapshot cũ?

**Bài 5 — Hoàn từng phần.** Transfer 120.000 đã hoàn 30.000, thử hoàn thêm 90.000 và 90.001. Nêu trường hợp nào thành công; sau hoàn đủ, thử thêm 1 VND.

**Bài 6 — Refund sai người nhận.** Refund của Transfer Alice→merchant lại debit Bob. Vì sao kiểm tra Bob đủ tiền là chưa đủ? Viết điều kiện liên kết Refund với original Transfer.

**Bài 7 — Replay và conflict.** Gửi lại `TX-003` đúng payload và sau đó gửi `TX-003` với loại `CashOut`. So sánh kết quả `applied`, số dòng journal và state.

**Bài 8 — Thời điểm và thứ tự.** Gửi Refund trước Transfer gốc, rồi thử Refund có timestamp sớm hơn Transfer. Dự đoán lỗi; giải thích vì sao timestamp cần nguồn đáng tin trong production.

**Bài 9 — Overflow.** TopUp `Long.MAX_VALUE` vào tài khoản đang có 1. `Math.addExact` ném exception gì? Vì sao dùng `+` thông thường có thể phá invariant?

**Bài 10 — Khác biệt type và tồn tại.** Tạo `AccountId("ghost")` hợp lệ về hình dạng nhưng không nằm trong `Ledger`, rồi thử chuyển tiền tới đó. Loại validation nào phát hiện lỗi?

**Bài 11 — Journal properties.** Thêm `checkOneStep`, áp dụng từng transaction và xác minh delta của TopUp, CashOut, Transfer, Refund. Vì sao kiểm tra tổng mọi ví vẫn chưa đủ để biết đã credit đúng tài khoản?

**Bài 12 — Batch thất bại.** Một batch có TopUp hợp lệ rồi CashOut thiếu tiền. `Engine.applyAll` ném lỗi. Snapshot trước đó có đổi không? Điều này có đồng nghĩa hai bước đã rollback nguyên tử trong database không?

**Bài 13 — Thêm subtype.** Thiết kế `record ServiceFee(TxId id, AccountId payer, AccountId feeAccount, long amountVnd, Instant occurredAt) implements Transaction`. Cập nhật `permits`, constructor, `entriesFor`, `externalDelta` và tests. Fee nội bộ phải có hai entry tổng 0.

**Bài 14 — Parser wire.** Viết parser cho `kind="transfer"` với `schemaVersion=1`, bắt buộc `id/from/to/amountVnd/occurredAt`. Thử amount dạng decimal string, JSON number, âm, overflow, kind lạ và field thừa.

**Bài 15 — Concurrency.** Bob có 40.000, hai worker đồng thời đọc cùng snapshot rồi tính hai CashOut 30.000 khác ID. Mô tả double spending nếu storage không khóa/so revision; đề xuất transaction/CAS.

**Bài 16 — Alias trong record.** Thêm `List<String> tags` vào Transfer. Nếu không dùng `List.copyOf`, caller có thể làm gì sau khi transaction đã áp dụng? Nếu phần tử là `StringBuilder`, vì sao `List.copyOf` đơn độc chưa đủ?

**Bài 17 — AoS, SoA và benchmark.** Tạo 10.000 Transaction records, áp dụng batch, rồi chiếu `kind/amount/occurredAt` thành cột để thống kê. Đo riêng tạo record, apply, projection, query, publish và GC. Vì sao kết quả không chứng minh sealed record có tốc độ truy cập kém?

**Bài 18 — Code review production.** Viết ít nhất năm yêu cầu trước khi dùng hệ này thật: authorization, transaction bền, idempotency key retention, audit/outbox, schema evolution, đối soát, limits và concurrency. Phân loại điều nào giải quyết bằng type, điều nào cần infrastructure.

### Hướng đối chiếu một số bài

- **Bài 3:** Alice 40.000, Bob 100.000, tổng 140.000.
- **Bài 5:** Hoàn thêm 90.000 là đủ 120.000; 90.001 hoặc thêm 1 VND sau khi đủ bị từ chối.
- **Bài 9:** `Math.addExact(1L, Long.MAX_VALUE)` ném `ArithmeticException`.
- **Bài 10:** ID hợp lệ về type nhưng không tồn tại trong `balances`; lỗi kiểm tra dựa trên state.
- **Bài 12:** `initial` không bị sửa trong RAM, nhưng không có bảo đảm rollback của một hệ thống external I/O nếu không xây transaction.
- **Bài 15:** Hai thay đổi độc lập trên cùng snapshot có thể đều “thành công” về tính toán nhưng không cùng được phép commit; cần đồng bộ tại điểm commit.
- **Bài 17:** Hãy tách `T_construct`, `T_apply`, `T_project`, `T_query` và `T_publish`, kiểm tra output, memory, allocation/GC cùng quyền sở hữu.

## 19. Mẫu báo cáo nghiệm thu

| Mục báo cáo | Bằng chứng |
| --- | --- |
| Môi trường | JDK version, lệnh build/run Java 17 |
| Đề bài | Bốn transaction types và bất biến từng loại |
| Domain model | Sealed hierarchy, value IDs, Ledger, JournalEntry |
| Oracle | Số dư 160.000 / 90.000 / 40.000; tổng 290.000 |
| Negative tests | Thiếu tiền, refund sai, amount không dương, overflow |
| Idempotency | Replay ID/payload giống và xung đột cùng ID |
| State ownership | Snapshot cũ không thay đổi; các Map được copy |
| Giới hạn | Chưa có DB/authorization, persistence và recovery |
| Mở rộng | Một subtype mới, parser hoặc property-based tests |
| Đo hiệu năng | Nếu có, nêu máy, workload, kết quả và chi phí toàn pipeline |

### Một lời giải thích thiết kế đạt yêu cầu

**Điểm mạnh:** `record` làm rõ component và dữ liệu đầu vào từng loại, `sealed` giới hạn tập subtype; hàm `Engine.apply` nhận snapshot rồi trả state mới theo hợp đồng, giúp kiểm thử đơn vị và replay dễ hơn.

**Giới hạn cần công bố:** Map-copy cho mỗi giao dịch không phù hợp trực tiếp với hệ cực lớn; state RAM chưa có commit bền; xử lý cạnh tranh giữa nhiều worker chưa được giải quyết; canonical constructor `Ledger` không tự chứng minh toàn bộ lịch sử. Chưa có authorization, outbox bền, reconciliation hay chế độ vận hành nhiều tenant.

**Hướng phát triển:** giữ sealed commands ở biên, validate/parsing theo version; ghi journal và processed IDs atomically với cập nhật state; xây read projections theo mẫu truy cập và benchmark đúng workload. Không tối ưu theo khẩu hiệu chỉ vì “record nhẹ” hay “SoA luôn nhanh”.

## 20. Tổng kết

**`record` và `sealed interface` biến hợp đồng thành cấu trúc code có thể kiểm tra.** Thay vì một object có nhiều trường null tùy tình huống, mỗi subtype giữ đúng những dữ liệu cần cho giao dịch ấy. Constructor kiểm tra bất biến độc lập với lịch sử; reducer kiểm tra các điều kiện dựa trên state như số dư, refund cap và idempotency. Kết quả là snapshot mới, không làm thay đổi snapshot mà reader đã nhận.

~~~text
Validate dữ liệu ngoài
    → Tạo subtype record hợp lệ
    → Áp dụng vào Ledger snapshot
    → Kiểm tra số dư / refund / overflow / idempotency
    → Trả Ledger mới + journal
    → Commit atomically tại storage production
    → Công bố projection / snapshot
    → Kiểm thử và đối soát theo oracle
~~~

Khi cần xử lý dữ liệu quy mô lớn, ta có thể thử batch, SoA, ECS-style ownership hoặc SIMD cho các tác vụ phân tích có cấu trúc phù hợp. Nhưng **hiệu năng không thay thế tính đúng**: người gửi phải bị trừ đúng tiền, người nhận được cộng đúng tiền, refund không vượt giao dịch gốc, replay không nhân đôi và mọi thay đổi có ranh giới commit rõ ràng. **Mô hình dữ liệu rõ hợp đồng là nền tảng để tối ưu an toàn.**
