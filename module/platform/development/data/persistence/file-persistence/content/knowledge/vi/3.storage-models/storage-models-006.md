# Thiết kế bất biến nghiệp vụ cần giữ sau mỗi lần cập nhật

Một hệ thống lưu trữ tệp chỉ đáng tin cậy khi dữ liệu sau mỗi lần cập nhật vẫn tuân thủ các quy tắc của nghiệp vụ. Ghi đủ byte, đổi tên nguyên tử hoặc gọi `FileChannel.force(true)` chưa tự bảo đảm điều đó. Những thao tác này xử lý việc lưu và công bố dữ liệu; ứng dụng vẫn phải xác định trạng thái nào hợp lệ, kiểm tra thay đổi trước khi commit và có cách khôi phục về một trạng thái hợp lệ sau sự cố.

Bất biến nghiệp vụ là điều kiện luôn phải đúng đối với mọi trạng thái đã được chấp nhận. Ví dụ, số dư tài khoản không được âm; mỗi giao dịch chỉ được áp dụng một lần; số thứ tự giao dịch phải tăng liên tục; tổng các bút toán phải khớp với số dư. Thiết kế lưu trữ bền vững cần biến các điều kiện đó thành quy tắc kiểm tra cụ thể trong cả luồng ghi, luồng đọc, phục hồi và kiểm thử.

## 1. Bất biến nghiệp vụ là gì?

Bất biến (invariant) là một mệnh đề phải đúng trước và sau mọi thao tác hợp lệ. Nếu một thao tác làm mệnh đề đó sai, thao tác phải bị từ chối hoặc dữ liệu phải được đưa vào trạng thái cách ly để xử lý.

Ví dụ trong một hệ thống ví điện tử:

- Số dư của tài khoản không bao giờ âm.
- Mỗi giao dịch có một mã duy nhất trong phạm vi tài khoản.
- Một giao dịch đã ghi nhận không được áp dụng lần thứ hai.
- Số thứ tự bút toán tăng đúng một đơn vị sau mỗi giao dịch được commit.
- Số dư sau giao dịch bằng số dư trước cộng với biến động của giao dịch.
- Đơn vị tiền tệ của tài khoản không tự thay đổi trong một bút toán.

Các điều kiện này có thể viết dưới dạng biểu thức:

\[
balance \geq 0
\]

\[
balance_{n} = balance_{n-1} + delta_{n}
\]

\[
sequence_{n} = sequence_{n-1} + 1
\]

Với một tài khoản có số dư ban đầu \(B_0\), sau \(n\) bút toán:

\[
B_n = B_0 + \sum_{i=1}^{n} delta_i
\]

Các công thức chỉ mô tả một phần hợp đồng. Ứng dụng còn phải kiểm tra mã giao dịch, đơn vị tiền, giới hạn nghiệp vụ, quyền thực hiện và trạng thái của đối tượng.

### 1.1. Phân biệt bất biến, tiền điều kiện và hậu điều kiện

Ba khái niệm liên quan nhưng có vai trò khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Bất biến | Luôn đúng với mọi trạng thái đã commit. | Số dư không âm. |
| Tiền điều kiện (precondition) | Phải đúng trước khi cho phép một lệnh chạy. | Tài khoản tồn tại, số tiền rút lớn hơn 0. |
| Hậu điều kiện (postcondition) | Phải đúng sau khi lệnh hoàn tất thành công. | Số dư mới bằng số dư cũ trừ số tiền rút. |

Tiền điều kiện và hậu điều kiện mô tả một chuyển trạng thái. Bất biến kiểm tra trạng thái được tạo ra có còn hợp lệ hay không. Một lệnh có thể thỏa tiền điều kiện nhưng vẫn tạo ra trạng thái sai nếu logic chuyển đổi bị lỗi; vì vậy cần kiểm tra cả hậu điều kiện và bất biến.

### 1.2. Phân loại bất biến

Khi phân tích nghiệp vụ, nên phân loại các quy tắc theo phạm vi để biết chúng cần được kiểm tra ở đâu:

| Nhóm | Ví dụ | Phạm vi kiểm tra |
|---|---|---|
| Trên một trường | `quantity >= 0`, mã không rỗng. | Khi giải mã và trước khi tạo trạng thái mới. |
| Giữa các trường | `start <= end`, `balance = opening + totalDelta`. | Trên toàn bộ đối tượng hoặc bản ghi liên quan. |
| Giữa nhiều bản ghi | Mã giao dịch không trùng, sequence liên tục. | Khi cập nhật index và khi phát lại journal. |
| Giữa nhiều đối tượng | Tổng tiền chuyển đi bằng tổng tiền nhận, trừ phí đã định nghĩa. | Trong cùng ranh giới giao dịch. |
| Theo vòng đời | Đơn hàng đã hủy không thể giao; giao dịch đã quyết toán không thể sửa. | Khi kiểm tra chuyển trạng thái. |
| Theo thời gian | Hạn mức theo ngày không bị vượt. | Khi xác định cửa sổ thời gian và cập nhật bộ đếm. |

Không phải mọi quy tắc đều có thể kiểm tra bằng một dòng `if`. Một số quy tắc phụ thuộc dữ liệu lịch sử hoặc nhiều tệp. Hãy xác định rõ dữ liệu nào là nguồn sự thật và ranh giới commit nào bao trùm các dữ liệu liên quan.

## 2. Bắt đầu từ quy tắc nghiệp vụ, không bắt đầu từ cấu trúc tệp

Trước khi chọn JSON, CSV, binary record hay cách tổ chức thư mục, hãy viết hợp đồng trạng thái. Một quy trình hữu ích gồm:

1. Liệt kê các đối tượng nghiệp vụ và trạng thái hợp lệ của chúng.
2. Liệt kê các lệnh có thể làm thay đổi trạng thái.
3. Viết bất biến dưới dạng biểu thức hoặc điều kiện có thể kiểm tra.
4. Xác định dữ liệu nào cần được cập nhật cùng nhau.
5. Chọn một điểm commit duy nhất cho mỗi thay đổi nghiệp vụ.
6. Xác định trạng thái có thể xuất hiện nếu tiến trình dừng ở từng bước.
7. Thiết kế cách phát hiện, từ chối hoặc phục hồi từng trạng thái lỗi.

Ví dụ, với thao tác rút tiền, hợp đồng có thể là:

| Thành phần | Quy tắc |
|---|---|
| Đầu vào | `transactionId` không rỗng; `amountMinor > 0`; account và currency hợp lệ. |
| Tiền điều kiện | Tài khoản đang hoạt động; giao dịch chưa được áp dụng; số dư đủ. |
| Chuyển trạng thái | `newBalance = oldBalance - amountMinor`. |
| Bất biến sau cập nhật | `newBalance >= 0`; sequence tăng một; mã giao dịch duy nhất. |
| Hậu điều kiện | Có đúng một bút toán rút tiền và số dư phản ánh bút toán đó. |
| Retry | Cùng `transactionId` và cùng nội dung trả về kết quả cũ; cùng ID nhưng nội dung khác phải bị từ chối. |

Viết hợp đồng trước giúp phát hiện những câu hỏi quan trọng: có cho phép số dư âm không, giao dịch có thể hủy sau khi commit không, retry có thể xảy ra không, hai tiến trình có thể cùng rút tiền không và dữ liệu nào phải nhất quán cùng lúc.

## 3. Một mô hình dữ liệu có thể kiểm chứng

Để minh họa, giả sử ứng dụng lưu một tài khoản bằng Java. Số tiền được biểu diễn bằng đơn vị nhỏ nhất của đồng tiền, chẳng hạn xu hoặc đồng, dưới dạng `long`; không dùng `float` hay `double` cho phép tính tiền.

Một trạng thái trong bộ nhớ có thể gồm:

```java
import java.util.Map;

record AppliedDebit(
        String transactionId,
        long amountMinor,
        long sequence,
        long balanceAfterMinor) {}

record AccountState(
        String accountId,
        String currency,
        long balanceMinor,
        long sequence,
        Map<String, AppliedDebit> appliedDebits) {

    AccountState {
        appliedDebits = Map.copyOf(appliedDebits);
    }
}

record DebitCommand(
        String accountId,
        String currency,
        String transactionId,
        long amountMinor) {}
```

`appliedDebits` minh họa một chỉ mục để tra cứu giao dịch đã áp dụng. Trong hệ thống lớn, chỉ mục này có thể được dựng lại từ journal hoặc được snapshot theo một chính sách giới hạn; không nhất thiết phải giữ toàn bộ lịch sử trong mọi lần ghi snapshot.

### 3.1. Kiểm tra trạng thái đã giải mã

Không nên tin dữ liệu chỉ vì nó parse được thành object Java. Một tệp JSON hợp lệ về cú pháp vẫn có thể chứa số dư âm, sequence âm hoặc currency không hợp lệ.

```java
static void validateState(AccountState state) {
    if (state.accountId() == null || state.accountId().isBlank()) {
        throw new IllegalStateException("Missing account ID");
    }
    if (state.currency() == null || state.currency().isBlank()) {
        throw new IllegalStateException("Missing currency");
    }
    if (state.balanceMinor() < 0) {
        throw new IllegalStateException("Negative balance");
    }
    if (state.sequence() < 0) {
        throw new IllegalStateException("Negative sequence");
    }

    for (Map.Entry<String, AppliedDebit> entry
            : state.appliedDebits().entrySet()) {
        AppliedDebit debit = entry.getValue();
        if (!entry.getKey().equals(debit.transactionId())) {
            throw new IllegalStateException("Transaction index mismatch");
        }
        if (debit.amountMinor() <= 0 || debit.sequence() <= 0) {
            throw new IllegalStateException("Invalid debit record");
        }
    }
}
```

Đây là kiểm tra cấu trúc và một phần bất biến. Khi có journal, ứng dụng còn phải kiểm tra quan hệ giữa từng bút toán, số dư trước và số dư sau. Chỉ kiểm tra object cuối cùng có `balance >= 0` chưa đủ để phát hiện một bút toán lịch sử bị sửa hoặc bị bỏ qua.

### 3.2. Kiểm tra chuyển trạng thái trước khi ghi

Logic nghiệp vụ nên là hàm xác định: nhận trạng thái hiện tại và lệnh, trả về trạng thái mới hoặc từ chối. Hàm này không nên tự ghi tệp, để có thể kiểm thử độc lập.

```java
import java.util.HashMap;
import java.util.Map;

static AccountState debit(AccountState current, DebitCommand command) {
    if (!current.accountId().equals(command.accountId())) {
        throw new IllegalArgumentException("Wrong account");
    }
    if (!current.currency().equals(command.currency())) {
        throw new IllegalArgumentException("Currency mismatch");
    }
    if (command.transactionId() == null
            || command.transactionId().isBlank()) {
        throw new IllegalArgumentException("Missing transaction ID");
    }
    if (command.amountMinor() <= 0) {
        throw new IllegalArgumentException("Amount must be positive");
    }

    AppliedDebit previous = current.appliedDebits()
            .get(command.transactionId());
    if (previous != null) {
        if (previous.amountMinor() != command.amountMinor()) {
            throw new IllegalArgumentException(
                    "Transaction ID was reused with different content");
        }
        // Cùng ID và cùng nội dung: caller trả lại kết quả đã ghi trước đó.
        return current;
    }

    long nextBalance;
    long nextSequence;
    try {
        nextBalance = Math.subtractExact(
                current.balanceMinor(), command.amountMinor());
        nextSequence = Math.addExact(current.sequence(), 1);
    } catch (ArithmeticException overflow) {
        throw new IllegalArgumentException("Numeric overflow", overflow);
    }

    if (nextBalance < 0) {
        throw new IllegalArgumentException("Insufficient funds");
    }

    AppliedDebit applied = new AppliedDebit(
            command.transactionId(),
            command.amountMinor(),
            nextSequence,
            nextBalance);

    Map<String, AppliedDebit> nextApplied =
            new HashMap<>(current.appliedDebits());
    nextApplied.put(command.transactionId(), applied);

    AccountState next = new AccountState(
            current.accountId(),
            current.currency(),
            nextBalance,
            nextSequence,
            nextApplied);

    validateState(next);
    return next;
}
```

`Math.subtractExact` và `Math.addExact` giúp phát hiện tràn số. Nếu phép tính tràn rồi âm thầm quay vòng, một số tiền rất lớn có thể tạo ra số dư sai mà kiểm tra nghiệp vụ thông thường không phát hiện đúng. Với tiền tệ, cần xác định rõ đơn vị nhỏ nhất, giới hạn giá trị và cách làm tròn ở tầng nghiệp vụ.

Hàm trên trả về trạng thái cũ khi nhận lại cùng giao dịch đã áp dụng. Trong ứng dụng thực tế, caller nên lấy kết quả đã lưu của giao dịch đó để trả lại cho client; không tạo một bút toán mới. Nếu cùng ID nhưng khác số tiền, tài khoản hoặc currency, phải coi đó là xung đột dữ liệu.

## 4. Bất biến phải được kiểm tra ở cả bốn thời điểm

Một lỗi thường gặp là chỉ kiểm tra dữ liệu đầu vào khi người dùng gửi lệnh. Dữ liệu còn có thể sai do bug ghi, nhiều writer, lỗi phần cứng, chỉnh sửa thủ công hoặc phục hồi không đầy đủ. Cần kiểm tra tại các ranh giới sau:

| Thời điểm | Việc cần làm | Mục tiêu |
|---|---|---|
| Khi nhận lệnh | Kiểm tra định dạng, quyền, tiền điều kiện và giới hạn. | Không nhận lệnh vốn đã sai. |
| Trước commit | Tính trạng thái kế tiếp và xác minh toàn bộ bất biến liên quan. | Không lưu một chuyển trạng thái sai. |
| Khi đọc hoặc khởi động | Kiểm tra schema, checksum, sequence và quan hệ giữa các bản ghi. | Không đưa dữ liệu hỏng vào bộ nhớ như trạng thái hợp lệ. |
| Sau phục hồi | Kiểm tra lại trạng thái cuối và các chỉ mục được dựng lại. | Chỉ tiếp tục phục vụ khi trạng thái đã nhất quán. |

Kiểm tra trước commit bảo vệ dữ liệu mới. Kiểm tra khi đọc bảo vệ ứng dụng trước dữ liệu đã hỏng hoặc cũ. Hai lớp này bổ sung cho nhau; không nên bỏ một lớp vì đã có lớp kia.

## 5. Chọn nguồn sự thật và ranh giới commit

Khi lưu một đối tượng trong một tệp, ứng dụng có thể ghi một phiên bản mới vào tệp tạm, đồng bộ nội dung rồi đổi tên nguyên tử. Nhưng khi một cập nhật phải thay đổi nhiều tệp, không thể mặc định rằng một chuỗi `Files.write` hoặc `Files.move` tạo thành một giao dịch.

Hãy xác định một nguồn sự thật (source of truth). Ví dụ với tài khoản:

- Journal là nguồn sự thật chứa các bút toán đã commit.
- Snapshot chứa trạng thái được tính từ một prefix của journal để tăng tốc khởi động.
- Index mã giao dịch giúp tra cứu retry nhanh, nhưng có thể dựng lại từ journal.
- Báo cáo hoặc cache khác là dữ liệu dẫn xuất và có thể tái tạo.

Khi snapshot hoặc index bị lỗi, ứng dụng có thể xây dựng lại chúng từ journal. Điều này giảm số đối tượng phải cùng commit trong một lần cập nhật nghiệp vụ.

### 5.1. Dùng journal làm nguồn sự thật

Một bản ghi journal có thể chứa:

```text
magic | formatVersion | recordLength | sequence
      | transactionId | accountId | currency
      | deltaMinor | balanceAfterMinor | checksum
```

Khi phát lại, ứng dụng kiểm tra:

1. Magic và version được hỗ trợ.
2. Độ dài nằm trong giới hạn cho phép và đủ byte.
3. Checksum khớp với payload.
4. Sequence bằng sequence trước cộng một.
5. Transaction ID chưa xuất hiện trước đó.
6. Currency và account ID đúng phạm vi journal.
7. `balanceAfterMinor` bằng `previousBalance + deltaMinor` và không âm.

Checksum giúp phát hiện nhiều dạng hỏng ngẫu nhiên; nó không xác thực người tạo nếu người khác có thể sửa cả payload lẫn checksum. Nếu cần chống giả mạo, cần cơ chế xác thực có khóa và quản lý khóa riêng.

### 5.2. Snapshot là dữ liệu dẫn xuất

Snapshot có thể chứa `accountId`, `currency`, `balanceMinor`, `sequence`, thông tin checkpoint và checksum. Nó phải chỉ rõ snapshot phản ánh journal đến sequence nào.

Khi khởi động:

1. Đọc snapshot mới nhất và kiểm tra định dạng, checksum cùng bất biến.
2. Xác định journal bắt đầu từ sequence nào sau checkpoint.
3. Phát lại các bản ghi hợp lệ có sequence tiếp theo.
4. Kiểm tra lại bất biến sau mỗi bản ghi và tại trạng thái cuối.
5. Nếu snapshot không hợp lệ, dựng lại từ một checkpoint tốt hơn hoặc từ journal còn đầy đủ.

Không được ghép một snapshot mới với một journal cũ hoặc một journal không thuộc generation đó. Lưu generation/checkpoint ID và checksum giúp phát hiện ghép nhầm.

## 6. Quy trình cập nhật bảo toàn bất biến

Với mô hình journal là nguồn sự thật, một lần rút tiền có thể theo trình tự sau:

1. Lấy khóa ghi ổn định cho tài khoản hoặc journal.
2. Đọc snapshot hợp lệ và phát lại phần journal còn lại để có trạng thái mới nhất.
3. Kiểm tra lệnh và tìm `transactionId`. Nếu đã áp dụng cùng nội dung, trả lại kết quả cũ; nếu ID bị dùng với nội dung khác, từ chối.
4. Tính trạng thái kế tiếp trong bộ nhớ và xác minh mọi bất biến.
5. Tạo một bản ghi journal hoàn chỉnh có sequence mới, delta, số dư sau và checksum.
6. Ghi hết bản ghi vào journal; gọi `FileChannel.force(true)` theo hợp đồng durability đã chọn.
7. Sau khi journal commit, cập nhật snapshot bằng tệp tạm và quy trình công bố nguyên tử.
8. Trả kết quả giao dịch theo điểm commit đã công bố.

Điểm commit của mô hình này là lúc bản ghi journal đã được ghi và yêu cầu đồng bộ hoàn tất theo giả định của môi trường. Snapshot được cập nhật sau đó và có thể bị trễ; khi snapshot lỗi, ứng dụng vẫn có thể phục hồi trạng thái từ journal. Cần báo lỗi vận hành về snapshot riêng, không diễn giải nhầm một lỗi cập nhật snapshot sau commit thành giao dịch nghiệp vụ đã rollback.

Nếu `force(true)` báo lỗi hoặc tiến trình chết trước khi trả kết quả cho caller, trạng thái giao dịch có thể chưa rõ đối với caller. Khi khởi động, phải kiểm tra journal. Caller nên retry bằng cùng `transactionId`; cơ chế idempotency sẽ xác định giao dịch đã commit hay chưa và tránh áp dụng hai lần.

### 6.1. Khóa trước khi đọc và sửa

Hai tiến trình có thể cùng đọc số dư 100.000, mỗi tiến trình rút 80.000 và mỗi tiến trình đều thấy lệnh hợp lệ. Nếu cả hai ghi dựa trên trạng thái cũ, tổng số tiền rút sẽ vượt số dư.

Vì vậy, vùng khóa phải bao trùm chuỗi đọc trạng thái mới nhất, kiểm tra lệnh, tạo bản ghi và commit. Dùng một tệp khóa ổn định, không khóa tệp dữ liệu rồi thay thế chính tệp đó bằng rename:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runWithWriterLock(Path lockPath, IoAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock ignored = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
```

Đây là khung minh họa. Mọi writer phải tuân thủ cùng giao thức khóa. `FileLock` có ngữ nghĩa phụ thuộc hệ điều hành và filesystem; các luồng trong cùng JVM có thể gặp `OverlappingFileLockException` khi xin vùng khóa chồng lấn, nên có thể cần thêm khóa trong tiến trình. Phải kiểm thử trên filesystem mạng nếu có nhiều máy cùng truy cập.

### 6.2. Kiểm soát cập nhật dựa trên phiên bản cũ

Ngoài khóa, mỗi snapshot có thể mang `version` hoặc `sequence`. Lệnh cập nhật có thể ghi rõ phiên bản mà client đã đọc. Nếu phiên bản hiện tại khác phiên bản client gửi lên, ứng dụng từ chối hoặc yêu cầu client đọc lại.

Đây là optimistic concurrency control. Nó giúp phát hiện cập nhật dựa trên dữ liệu cũ, nhưng không thay thế khóa khi thao tác ghi vẫn có thể xảy ra đồng thời. Với mô hình nhiều writer, thường cần kết hợp khóa hoặc cơ chế commit có tính nguyên tử với kiểm tra version.

## 7. Ghi nguyên tử và cập nhật nhiều tệp

### 7.1. Một tệp trạng thái

Nếu toàn bộ trạng thái nghiệp vụ nằm trong một tệp, có thể ghi phiên bản mới vào tệp tạm cùng thư mục, gọi `force(true)`, rồi dùng `Files.move` với `ATOMIC_MOVE` nếu provider hỗ trợ. Điều này giúp người đọc quan sát phiên bản cũ hoặc mới thay vì một phần nội dung đang ghi.

Tuy nhiên, atomic move không tự bảo đảm metadata thư mục đã bền vững sau mất điện. Một số nền tảng cần đồng bộ thư mục cha bằng cơ chế riêng. Java chuẩn không cung cấp directory fsync thống nhất trên mọi hệ điều hành; phải xác định rõ giới hạn nền tảng và không tuyên bố mức durability cao hơn các bước thực hiện.

### 7.2. Nhiều tệp cùng thuộc một giao dịch

Giả sử một lần chuyển tiền phải cập nhật hai tài khoản và một tệp lịch sử. Nếu ứng dụng ghi ba tệp lần lượt, sự cố sau tệp thứ hai có thể để lại trạng thái một bên đã trừ tiền, bên kia chưa nhận tiền. Bất biến tổng tiền không còn đúng.

Có hai hướng thiết kế thường dùng:

**Một journal giao dịch chung:** ghi một record chứa toàn bộ các vế của giao dịch, ví dụ debit account A và credit account B, trong cùng một envelope có length và checksum. Chỉ áp dụng record khi toàn bộ envelope hợp lệ. Các snapshot tài khoản được dựng lại từ journal. Điểm commit là record chung đã được đồng bộ.

**Các generation bất biến và manifest:** tạo toàn bộ tệp thuộc generation mới với tên riêng; ghi và đồng bộ từng tệp; tạo manifest chứa generation, danh sách tệp, kích thước và checksum; ghi manifest tạm, đồng bộ rồi công bố manifest bằng thao tác nguyên tử. Reader chỉ sử dụng generation được manifest hiện hành tham chiếu. Tệp generation cũ được giữ lại cho đến khi generation mới được xác minh và không còn reader cần nó.

Manifest giúp xác định một nhóm tệp thuộc cùng phiên bản. Độ bền của việc đổi manifest vẫn phụ thuộc atomic move, đồng bộ metadata thư mục và filesystem cụ thể. Nếu không thể bảo đảm các bước đó, cần ghi rõ mức bảo vệ và có giao thức phục hồi tương ứng.

Không dùng một cờ `done=true` trong một tệp riêng như thể nó tự tạo giao dịch cho các tệp khác. Cờ commit chỉ có ý nghĩa khi giao thức xác định rõ dữ liệu nào phải được ghi trước, cách kiểm tra chúng và cách phục hồi nếu cờ hoặc dữ liệu bị ghi dở.

## 8. Phục hồi mà vẫn giữ bất biến

Khởi động lại không chỉ là đọc file vào object. Đây là lúc ứng dụng phải xác định dữ liệu nào đã commit, phần nào dở dang và trạng thái nào có thể tin cậy.

### 8.1. Quét journal

Khi đọc journal, chỉ chấp nhận bản ghi nếu framing, độ dài, checksum, sequence và bất biến nghiệp vụ đều hợp lệ. Nếu bản ghi cuối bị cắt do sự cố trong lúc append, ứng dụng có thể dừng tại bản ghi hợp lệ cuối cùng và xử lý phần đuôi theo chính sách đã định.

Không nên tự động bỏ qua một bản ghi lỗi nằm giữa journal rồi tiếp tục áp dụng các bản ghi phía sau. Làm vậy có thể tạo trạng thái mà sequence và số dư không còn quan hệ đúng. Lỗi ở giữa thường cần dừng khởi động, cách ly dữ liệu và phục hồi từ backup hoặc quy trình sửa chữa được kiểm soát.

### 8.2. Phân biệt đuôi chưa hoàn chỉnh và dữ liệu hỏng

| Tình huống | Cách nhận diện | Hướng xử lý |
|---|---|---|
| EOF trước khi có header đầy đủ | Không đủ byte cho header cuối. | Coi là phần ghi dở ở cuối nếu mọi bản ghi trước hợp lệ. |
| Header có length nhưng payload chưa đủ | Số byte còn lại nhỏ hơn length khai báo. | Không áp dụng bản ghi; cách ly hoặc cắt phần đuôi theo chính sách. |
| Checksum sai ở bản ghi cuối | Payload đủ nhưng checksum không khớp. | Không commit bản ghi đó; lưu bằng chứng và xử lý đuôi lỗi. |
| Checksum sai ở giữa journal | Các bản ghi sau vẫn tồn tại. | Dừng phục hồi; không bỏ qua âm thầm. |
| Sequence bị nhảy hoặc lặp | Không bằng sequence trước cộng một. | Dừng và xác định thiếu, trùng hoặc sai generation. |
| Số dư sau không khớp phép tính | `balanceAfter != previousBalance + delta`. | Coi là vi phạm bất biến, không tiếp tục phục vụ. |

Checksum phát hiện hỏng byte với xác suất cao tùy thuật toán, nhưng không thay thế kiểm tra nghiệp vụ. Một bản ghi có checksum đúng vẫn có thể ghi một khoản rút khiến số dư âm.

### 8.3. Phục hồi có thể chạy lại

Quá trình phục hồi cũng có thể bị dừng giữa chừng. Vì vậy, hãy thiết kế để chạy lại an toàn:

- Giữ nguyên journal nguồn cho đến khi snapshot mới đã được ghi, đồng bộ và kiểm tra.
- Snapshot phải chứa sequence/checkpoint rõ ràng.
- Phát lại từ checkpoint tiếp theo, không áp dụng lại một bản ghi đã nằm trong snapshot.
- Chỉ xóa hoặc xoay vòng journal cũ sau khi manifest/checkpoint mới đã được công bố và có thể phục hồi.
- Nếu một bước dọn dẹp thất bại, lần khởi động sau có thể thực hiện lại mà không làm thay đổi kết quả nghiệp vụ.

Các bước này giúp thao tác phục hồi có tính idempotent. Một lần chạy lại không tạo thêm bút toán hoặc làm số dư thay đổi lần thứ hai.

## 9. Idempotency và retry từ bên gọi

Trong hệ thống tệp, lỗi có thể xảy ra sau khi dữ liệu đã commit nhưng trước khi caller nhận được phản hồi. Caller không biết chắc lệnh đã thành công hay chưa và có thể gửi lại.

Một `transactionId` ổn định cho mỗi ý định nghiệp vụ giúp xử lý trường hợp này:

1. Caller tạo ID một lần và giữ ID đó khi retry.
2. Writer kiểm tra ID trong journal hoặc index.
3. Nếu ID chưa tồn tại, kiểm tra lệnh và thực hiện commit.
4. Nếu ID đã tồn tại với cùng nội dung, trả lại kết quả đã lưu.
5. Nếu ID đã tồn tại với nội dung khác, từ chối vì xung đột.

Không tạo ID mới cho mỗi lần retry; nếu không, một yêu cầu rút tiền có thể bị áp dụng nhiều lần. Cũng không chỉ lưu boolean `processed` mà thiếu kết quả và nội dung gốc, vì ứng dụng cần phân biệt retry hợp lệ với việc tái sử dụng ID sai mục đích.

Idempotency không tự bảo đảm hai writer không ghi đồng thời. Kiểm tra ID và append record phải nằm trong cùng vùng khóa hoặc giao thức commit nguyên tử; nếu không, hai writer có thể cùng thấy ID chưa tồn tại và cùng ghi.

## 10. Kiểm thử bất biến theo trạng thái và theo sự cố

Kiểm thử không chỉ xác nhận một hàm trả về số dư đúng trong trường hợp bình thường. Cần chứng minh rằng mọi đường đi hợp lệ đều giữ bất biến, còn đường đi lỗi không công bố trạng thái sai.

### 10.1. Unit test cho chuyển trạng thái

Kiểm thử các trường hợp:

- Rút tiền hợp lệ làm số dư giảm đúng.
- Rút nhiều hơn số dư bị từ chối và trạng thái cũ không đổi.
- Số tiền bằng 0 hoặc âm bị từ chối.
- Giao dịch trùng ID và cùng nội dung không tạo sequence mới.
- Giao dịch trùng ID nhưng khác số tiền bị từ chối.
- Tràn `long` bị phát hiện.
- Currency hoặc account ID không khớp bị từ chối.

### 10.2. Kiểm thử thuộc tính (property-based testing)

Có thể sinh ngẫu nhiên chuỗi lệnh nạp/rút hợp lệ và xác minh sau mỗi bước:

- `balance >= 0`.
- `sequence` tăng đúng theo số giao dịch mới được chấp nhận.
- Mỗi `transactionId` xuất hiện tối đa một lần trong ledger.
- `balance = openingBalance + sum(delta)`.
- Phát lại toàn bộ journal cho kết quả giống trạng thái trong bộ nhớ.

Kiểm thử thuộc tính hữu ích vì nó tìm được chuỗi thao tác dài mà ví dụ viết tay dễ bỏ sót.

### 10.3. Fault injection và crash testing

Chèn lỗi tại các điểm: trước khi ghi header, giữa payload, khi ghi checksum, trước `force`, sau `force`, khi tạo snapshot tạm, sau khi move và trong lúc cập nhật manifest. Sau mỗi lần giả lập, khởi động lại và xác minh:

- Giao dịch chưa commit không làm thay đổi trạng thái nghiệp vụ.
- Giao dịch đã commit chỉ được áp dụng một lần.
- Snapshot có thể được dựng lại từ journal.
- Không có trạng thái số dư âm hoặc sequence sai được công bố.
- Tệp lỗi được phát hiện và xử lý theo đúng chính sách.

Kill process không tương đương với mất điện: kernel và thiết bị vẫn có thể tiếp tục ghi dữ liệu sau khi tiến trình chết. Cần kiểm thử mất điện hoặc lỗi storage ở môi trường phù hợp nếu hợp đồng yêu cầu chịu được các sự cố đó.

### 10.4. Kiểm thử nhiều writer

Chạy nhiều thread và nhiều process gửi lệnh đồng thời. Sau khi hoàn tất, phát lại journal và kiểm tra tổng số dư, số sequence, tính duy nhất của ID và mọi bất biến khác. Bao gồm trường hợp hai writer cùng dùng một transaction ID, hai writer cùng rút gần hết số dư và một writer chết trong khi đang giữ khóa.

## 11. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách thiết kế đúng |
|---|---|---|
| Chỉ validate input, không validate trạng thái sau chuyển đổi. | Bug tính toán có thể ghi trạng thái bất hợp lệ. | Kiểm tra tiền điều kiện, hậu điều kiện và bất biến. |
| Ghi nhiều tệp liên tiếp rồi coi như một giao dịch. | Sự cố giữa các lần ghi làm dữ liệu lệch nhau. | Dùng journal chung hoặc generation + manifest. |
| Cập nhật snapshot trước journal. | Snapshot có thể chứa trạng thái chưa commit. | Commit journal trước, snapshot là dữ liệu dẫn xuất. |
| Dùng timestamp làm sequence. | Timestamp có thể trùng, lùi hoặc bị làm tròn. | Dùng bộ đếm tăng đơn điệu do ứng dụng quản lý. |
| Retry tạo transaction ID mới. | Một ý định có thể bị áp dụng nhiều lần. | Giữ ID ổn định và kiểm tra nội dung giao dịch. |
| Kiểm tra ID rồi ghi mà không khóa. | Hai writer có thể cùng vượt qua kiểm tra. | Bao trùm kiểm tra và commit bằng cùng giao thức khóa. |
| Bỏ qua record lỗi ở giữa journal. | Trạng thái phát lại có thể sai mà khó phát hiện. | Dừng, cách ly và phục hồi từ nguồn đáng tin cậy. |
| Xóa journal sau khi vừa ghi snapshot. | Có thể mất nguồn phục hồi nếu snapshot chưa bền vững. | Chỉ dọn sau khi checkpoint mới được công bố và xác minh. |
| Coi checksum là kiểm tra nghiệp vụ. | Bản ghi hợp lệ về byte vẫn có thể sai logic. | Kiểm tra checksum và bất biến nghiệp vụ riêng biệt. |

## 12. Checklist thiết kế trước khi đưa vào vận hành

- [ ] Mọi bất biến quan trọng được viết thành điều kiện kiểm tra được.
- [ ] Tiền điều kiện, hậu điều kiện và trạng thái hợp lệ đã được xác định.
- [ ] Có một nguồn sự thật rõ ràng cho dữ liệu đã commit.
- [ ] Ranh giới commit bao trùm tất cả dữ liệu cần thay đổi cùng nhau.
- [ ] Trạng thái kế tiếp được tính và validate trước khi ghi.
- [ ] Dùng kiểu số và phép tính có kiểm soát tràn cho dữ liệu nghiệp vụ.
- [ ] Có sequence/generation và transaction ID để chống trùng, phát hiện thiếu.
- [ ] Giao thức khóa bao trùm đọc trạng thái, kiểm tra và commit.
- [ ] Journal có framing, giới hạn độ dài, version và checksum.
- [ ] Snapshot ghi rõ checkpoint và có thể dựng lại từ nguồn sự thật.
- [ ] Phục hồi kiểm tra cả tính toàn vẹn byte lẫn bất biến nghiệp vụ.
- [ ] Retry dùng cùng ID và trả lại kết quả đã commit.
- [ ] Đã kiểm thử lỗi I/O, crash, mất điện theo yêu cầu và nhiều writer.
- [ ] Backup và restore giữ được một generation nhất quán.

## Kết luận

Bất biến nghiệp vụ xác định trạng thái nào được phép tồn tại sau mỗi lần cập nhật. Ứng dụng cần mô tả chúng bằng điều kiện cụ thể, kiểm tra lệnh trước khi commit, kiểm tra trạng thái mới và xác minh lại khi đọc hoặc phục hồi. Với lưu trữ tệp, việc chọn một nguồn sự thật, journal có thể phát lại, snapshot có checkpoint, khóa liên tiến trình và transaction ID ổn định giúp giữ các quy tắc đó qua lỗi và retry.

Ghi nguyên tử và đồng bộ dữ liệu bảo vệ quá trình lưu; bất biến, ranh giới commit và phục hồi bảo vệ ý nghĩa nghiệp vụ. Chỉ khi hai phần được thiết kế cùng nhau, ứng dụng mới có thể bảo đảm rằng mỗi cập nhật được chấp nhận đều để lại một trạng thái hợp lệ, có thể kiểm chứng và có thể khôi phục.
